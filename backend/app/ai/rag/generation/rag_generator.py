"""Grounded RAG generation engine producing validated structured responses & citations."""

from typing import Any

from sqlalchemy.orm import Session

from app.ai.rag.generation.citation_builder import build_knowledge_chat_response
from app.ai.rag.rag_pipeline import run_rag_pipeline
from app.ai.rag.schemas.answer import KnowledgeChatResponse
from app.ai.rag.services.document_service import validate_owned_document_ids
from app.ai.rag.services.generation_service import generate_grounded_answer
from app.ai.services.embedding_service import GeminiEmbeddingService
from app.models.user import User


def generate_knowledge_chat_response(
    db: Session,
    user: User,
    *,
    question: str,
    document_ids: list[str] | None = None,
    embedding_service: GeminiEmbeddingService | None = None,
    gemini_client: Any = None,
    llm_client: Any = None,
) -> KnowledgeChatResponse:
    """Validate ownership of selected documents and run the grounded RAG chat pipeline."""
    scoped_ids = validate_owned_document_ids(db, user, document_ids)
    rag_answer = run_rag_pipeline(
        db,
        user,
        question=question,
        document_ids=scoped_ids,
        embedding_service=embedding_service,
        llm_client=llm_client or gemini_client,
    )
    return build_knowledge_chat_response(rag_answer)


__all__ = ["generate_grounded_answer", "generate_knowledge_chat_response"]
