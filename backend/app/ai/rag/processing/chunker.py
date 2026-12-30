"""Configurable recursive chunker preserving page numbers and character offsets."""

from app.ai.rag.chunking import DEFAULT_SEPARATORS, split_pages_into_chunks

__all__ = ["DEFAULT_SEPARATORS", "split_pages_into_chunks"]
