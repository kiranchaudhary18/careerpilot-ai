"""Document upload and metadata schemas for the RAG knowledge base."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

DocumentType = Literal[
    "resume",
    "job_description",
    "career_guidance",
    "technical_learning",
    "interview_prep",
    "other",
]


class DocumentResponse(BaseModel):
    """Safe document metadata response (never leaks internal file_path)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    document_type: str
    file_type: str | None = None
    file_size: int | None = None
    total_pages: int | None = None
    processing_status: str
    total_chunks: int
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class PaginatedDocumentsResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int


class DocumentChunkResponse(BaseModel):
    """Paginated stored chunk representation (excludes raw embedding vector)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_index: int
    page_number: int | None = None
    start_position: int | None = None
    end_position: int | None = None
    content: str
    embedding_model: str | None = None
    token_count: int | None = None
    metadata: dict = {}
    created_at: datetime


class PaginatedChunksResponse(BaseModel):
    document_id: str
    items: list[DocumentChunkResponse]
    total: int
    page: int
    page_size: int
