"""pgvector cosine similarity retriever enforcing strict user ownership."""

from app.ai.rag.retrieval._engine import semantic_retrieve_chunks

__all__ = ["semantic_retrieve_chunks"]
