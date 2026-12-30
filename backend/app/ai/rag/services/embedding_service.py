"""RAG embedding wrapper reusing the Step 5 GeminiEmbeddingService."""

from app.ai.services.embedding_service import (
    EmbeddingResult,
    GeminiEmbeddingService,
    get_embedding_config,
)


def embed_document_chunks(
    texts: list[str],
    *,
    embedding_service: GeminiEmbeddingService | None = None,
) -> list[EmbeddingResult]:
    """Generate retrieval-document embeddings in batches for document chunks."""
    if not texts:
        return []
    config = embedding_service.config if embedding_service else get_embedding_config("job")
    service = embedding_service or GeminiEmbeddingService(config=config)
    return service.embed_batch(texts, task_type=config.task_type)


def embed_rag_query(
    query: str,
    *,
    embedding_service: GeminiEmbeddingService | None = None,
) -> EmbeddingResult:
    """Generate a retrieval-query embedding using the configured query task type."""
    config = embedding_service.config if embedding_service else get_embedding_config("query")
    service = embedding_service or GeminiEmbeddingService(config=config)
    return service.embed_text(query, task_type=config.task_type)
