"""Chunk data structures for RAG ingestion and persistence."""

from pydantic import BaseModel, ConfigDict, Field


class LoadedPage(BaseModel):
    """Single extracted page/section preserving provenance."""

    page_number: int = Field(..., ge=1)
    content: str
    source_filename: str


class TextChunk(BaseModel):
    """Chunk produced by recursive character text splitting."""

    model_config = ConfigDict(extra="ignore")

    chunk_index: int = Field(..., ge=0)
    page_number: int = Field(..., ge=1)
    start_position: int = Field(default=0, ge=0)
    end_position: int = Field(default=0, ge=0)
    source_filename: str
    content: str
    token_count: int = Field(..., ge=0)
    metadata: dict = Field(default_factory=dict)
