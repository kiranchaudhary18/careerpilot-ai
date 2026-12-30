"""End-to-end RAG pipeline: Query -> Hybrid Retrieval -> Rerank -> Context -> Generate -> Cite."""

from typing import Any

from sqlalchemy.orm import Session

from app.ai.agents.memory import get_user_conversation, load_recent_messages
from app.ai.rag.context_builder import build_rag_context
from app.ai.rag.schemas.answer import RAGAnswerResponse
from app.ai.rag.services.generation_service import generate_grounded_answer
from app.ai.rag.services.retrieval_service import search_user_knowledge
from app.ai.services.embedding_service import GeminiEmbeddingService
from app.models.user import User


def _build_conversation_summary(db: Session, user: User, conversation_id: str | None) -> str | None:
    if not conversation_id:
        return None
    # Strictly verify conversation ownership before loading any history!
    conv = get_user_conversation(db, user, conversation_id)
    recent = load_recent_messages(db, conv.id, max_messages=6)
    if not recent:
        return None
    return "\n".join(f"{m.role.upper()}: {m.content[:300]}" for m in recent)


def run_rag_pipeline(
    db: Session,
    user: User,
    *,
    question: str,
    document_ids: list[str] | None = None,
    document_type: str | None = None,
    conversation_id: str | None = None,
    top_k: int = 5,
    mode: str = "hybrid",
    embedding_service: GeminiEmbeddingService | None = None,
    gemini_client: Any = None,
    llm_client: Any = None,
) -> RAGAnswerResponse:
    """Execute complete grounded RAG answer pipeline strictly scoped to `user`."""
    conv_summary = _build_conversation_summary(db, user, conversation_id)
    retrieved = search_user_knowledge(
        db,
        user,
        query=question,
        mode=mode,
        top_k=top_k,
        document_ids=document_ids,
        document_type=document_type,
        embedding_service=embedding_service,
    )
    context_prompt, selected_chunks = build_rag_context(
        question,
        retrieved,
        conversation_summary=conv_summary,
    )
    return generate_grounded_answer(
        prompt_context=context_prompt,
        retrieved_chunks=selected_chunks,
        llm_client=llm_client or gemini_client,
    )
