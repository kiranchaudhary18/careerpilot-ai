"""Configurable RAG runtime parameters sourced from Pydantic Settings."""

from dataclasses import dataclass

from app.core.config import get_settings

ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".txt"}
ALLOWED_DOCUMENT_TYPES = {
    "resume",
    "job_description",
    "career_guidance",
    "technical_learning",
    "interview_prep",
    "other",
}


@dataclass(frozen=True)
class RAGConfig:
    chunk_size: int
    chunk_overlap: int
    top_k: int
    similarity_threshold: float
    max_context_chunks: int
    rrf_k: int
    enable_reranking: bool
    max_context_chars: int
    prompt_version: str


def get_rag_config() -> RAGConfig:
    settings = get_settings()
    effective_chunk_size = settings.chunk_size if settings.chunk_size is not None else settings.rag_chunk_size
    effective_overlap = settings.chunk_overlap if settings.chunk_overlap is not None else settings.rag_chunk_overlap
    overlap = min(effective_overlap, max(0, effective_chunk_size - 1))
    return RAGConfig(
        chunk_size=effective_chunk_size,
        chunk_overlap=overlap,
        top_k=settings.rag_top_k,
        similarity_threshold=settings.rag_similarity_threshold,
        max_context_chunks=settings.rag_max_context_chunks,
        rrf_k=settings.rag_rrf_k,
        enable_reranking=settings.rag_enable_reranking,
        max_context_chars=settings.rag_max_context_chars,
        prompt_version=settings.rag_prompt_version,
    )
