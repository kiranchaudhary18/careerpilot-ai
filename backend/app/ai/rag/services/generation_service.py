"""Grounded RAG answer generation service (default provider: Groq)."""

from typing import Any

from app.ai.providers import get_llm_provider
from app.ai.rag.citations import validate_and_build_answer
from app.ai.rag.prompts import RAG_SYSTEM_INSTRUCTION
from app.ai.rag.schemas.answer import GeneratedAnswerDraft, RAGAnswerResponse
from app.ai.rag.schemas.retrieval import RetrievedChunk


def generate_grounded_answer(
    *,
    prompt_context: str,
    retrieved_chunks: list[RetrievedChunk],
    gemini_client: Any = None,
    llm_client: Any = None,
) -> RAGAnswerResponse:
    """Return an explicit insufficient-context response or generate & validate citations."""
    if not retrieved_chunks:
        return RAGAnswerResponse(
            answer=(
                "Your uploaded documents do not contain sufficient relevant information "
                "to answer this question."
            ),
            confidence="low",
            sources=[],
            insufficient_context=True,
        )

    client = llm_client or gemini_client or get_llm_provider()
    draft, _usage = client.generate_structured(
        system_instruction=RAG_SYSTEM_INSTRUCTION,
        prompt=prompt_context,
        response_schema=GeneratedAnswerDraft,
    )
    return validate_and_build_answer(draft, retrieved_chunks)
