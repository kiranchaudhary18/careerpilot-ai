"""RAG processing subpackage: text cleaning, recursive chunking, and metadata."""

from app.ai.rag.processing.chunker import split_pages_into_chunks
from app.ai.rag.processing.metadata_extractor import extract_chunk_metadata
from app.ai.rag.processing.text_cleaner import clean_document_text

__all__ = [
    "clean_document_text",
    "split_pages_into_chunks",
    "extract_chunk_metadata",
]
