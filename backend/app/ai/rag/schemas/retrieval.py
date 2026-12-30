"""Schemas for semantic, keyword, hybrid retrieval, and reranking."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RetrievedChunk(BaseModel):
    """Single retrieved chunk with scores and complete source metadata."""

    model_config = ConfigDict(extra="ignore")

    chunk_id: str
    document_id: str
    filename: str
    document_type: str
    chunk_index: int
    page_number: int | None = None
    content: str
    vector_score: float | None = None
    keyword_score: float | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    final_score: float = 0.0
    metadata: dict = Field(default_factory=dict)


class KnowledgeSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=1000)
    document_ids: list[str] | None = None
    document_type: str | None = None
    uploaded_after: datetime | None = None
    uploaded_before: datetime | None = None
    document_status: str = Field(
        default="completed",
        pattern="^(pending|processing|completed|failed)$",
    )
    top_k: int = Field(default=5, ge=1, le=20)
    mode: str = Field(default="hybrid", pattern="^(semantic|keyword|hybrid)$")


class KnowledgeSearchResponse(BaseModel):
    query: str
    mode: str
    total: int
    items: list[RetrievedChunk] = Field(default_factory=list)


class SearchHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    query: str
    mode: str
    result_count: int
    filters: dict = Field(default_factory=dict)
    created_at: datetime


class PaginatedSearchHistoryResponse(BaseModel):
    items: list[SearchHistoryItem]
    total: int
    page: int
    page_size: int
