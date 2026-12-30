"""Typed metadata filter definitions for RAG document retrieval."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class RetrievalFilters(BaseModel):
    """Ownership-safe filters applied before vector/keyword ranking."""

    model_config = ConfigDict(extra="forbid")

    document_ids: list[str] | None = None
    document_type: str | None = None
    uploaded_after: datetime | None = None
    uploaded_before: datetime | None = None
    document_status: Literal["pending", "processing", "completed", "failed"] = "completed"
