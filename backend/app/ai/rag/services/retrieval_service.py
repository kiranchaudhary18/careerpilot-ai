"""Service facade exposing RAG retrieval and query-history functions to routes and tools."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag.retrieval import hybrid_retrieve_chunks
from app.ai.rag.schemas.retrieval import RetrievedChunk
from app.ai.services.embedding_service import GeminiEmbeddingService
from app.models.document import KnowledgeSearchHistory
from app.models.user import User


def search_user_knowledge(
    db: Session,
    user: User,
    *,
    query: str,
    mode: str = "hybrid",
    top_k: int = 5,
    similarity_threshold: float | None = None,
    document_ids: list[str] | None = None,
    document_type: str | None = None,
    uploaded_after: datetime | None = None,
    uploaded_before: datetime | None = None,
    document_status: str = "completed",
    embedding_service: GeminiEmbeddingService | None = None,
) -> list[RetrievedChunk]:
    return hybrid_retrieve_chunks(
        db,
        user,
        query,
        mode=mode,
        top_k=top_k,
        similarity_threshold=similarity_threshold,
        document_ids=document_ids,
        document_type=document_type,
        uploaded_after=uploaded_after,
        uploaded_before=uploaded_before,
        document_status=document_status,
        embedding_service=embedding_service,
    )


def record_search_history(
    db: Session,
    user: User,
    *,
    query: str,
    mode: str,
    result_count: int,
    filters: dict | None = None,
) -> KnowledgeSearchHistory:
    """Persist lightweight user-scoped search history without storing document contents."""
    entry = KnowledgeSearchHistory(
        user_id=user.id,
        query=query[:1000],
        mode=mode,
        result_count=result_count,
        filters=filters or {},
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_search_history(
    db: Session,
    user: User,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[KnowledgeSearchHistory], int]:
    """Return paginated search history strictly for the authenticated user."""
    stmt = (
        select(KnowledgeSearchHistory)
        .where(KnowledgeSearchHistory.user_id == user.id)
        .order_by(KnowledgeSearchHistory.created_at.desc())
    )
    all_rows = list(db.execute(stmt).scalars().all())
    total = len(all_rows)
    start = (page - 1) * page_size
    return all_rows[start : start + page_size], total
