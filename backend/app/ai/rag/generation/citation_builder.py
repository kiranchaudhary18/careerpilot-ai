"""Verified citation builder guaranteeing sources link to actual retrieved chunks."""

from app.ai.rag.citations import validate_and_build_answer
from app.ai.rag.schemas.answer import (
    KnowledgeChatResponse,
    KnowledgeChatSource,
    RAGAnswerResponse,
)


def build_knowledge_chat_response(answer: RAGAnswerResponse) -> KnowledgeChatResponse:
    """Adapt validated RAGAnswerResponse to the /api/v1/knowledge/chat contract."""
    sources = [
        KnowledgeChatSource(
            document_id=src.document_id,
            filename=src.filename,
            chunk_id=src.chunk_id,
            page_number=src.page_number,
            relevance_score=src.relevance_score,
            supporting_excerpt=src.supporting_text,
        )
        for src in answer.sources
    ]

    limitations: list[str] = []
    if answer.insufficient_context:
        limitations.append(
            "The uploaded knowledge base does not contain sufficient information to answer this question."
        )
    elif not sources:
        limitations.append(
            "No verifiable source chunk citations were attached to this answer; treat it with low confidence."
        )
    elif answer.confidence == "low":
        limitations.append(
            "Retrieved context provides only partial or low-confidence support for this question."
        )

    return KnowledgeChatResponse(
        answer=answer.answer,
        has_sufficient_context=not answer.insufficient_context,
        sources=sources,
        limitations=limitations,
    )


__all__ = ["validate_and_build_answer", "build_knowledge_chat_response"]
