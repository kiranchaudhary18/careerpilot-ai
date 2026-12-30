"""RAG embeddings subpackage reusing Step 5 GeminiEmbeddingService."""

from app.ai.rag.embeddings.document_embedding import (
    detect_incompatible_chunks,
    embed_document_chunks,
    embed_rag_query,
)

__all__ = [
    "embed_document_chunks",
    "embed_rag_query",
    "detect_incompatible_chunks",
]
