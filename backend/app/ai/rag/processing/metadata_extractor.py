"""Structured metadata builder for RAG document chunks."""

from pathlib import Path
from typing import Any

from app.ai.rag.schemas.chunk import TextChunk


def extract_chunk_metadata(
    chunk: TextChunk,
    *,
    document_type: str = "other",
) -> dict[str, Any]:
    """Build normalized citation-ready metadata dictionary for a TextChunk."""
    extension = Path(chunk.source_filename).suffix.lower().lstrip(".") or "unknown"
    return {
        **chunk.metadata,
        "document_type": document_type,
        "file_type": extension,
        "source_filename": chunk.source_filename,
        "page_number": chunk.page_number,
        "start_position": chunk.start_position,
        "end_position": chunk.end_position,
        "chunk_length": len(chunk.content),
        "token_count": chunk.token_count,
    }
