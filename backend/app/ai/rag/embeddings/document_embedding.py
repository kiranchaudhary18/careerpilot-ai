"""Document chunk embedding helper with model/dimension compatibility checks."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag.services.embedding_service import embed_document_chunks, embed_rag_query
from app.ai.services.embedding_service import get_embedding_config
from app.models.document import DocumentChunk


def detect_incompatible_chunks(
    db: Session,
    *,
    document_id: str,
    user_id: str,
) -> list[str]:
    """Return chunk IDs whose stored embedding model or dimension mismatches config.

    Supports safe detection prior to calling the document reprocess endpoint.
    """
    cfg = get_embedding_config("job")
    chunks = (
        db.execute(
            select(DocumentChunk).where(
                DocumentChunk.document_id == document_id,
                DocumentChunk.user_id == user_id,
            )
        )
        .scalars()
        .all()
    )
    incompatible: list[str] = []
    for chunk in chunks:
        if chunk.embedding is None:
            incompatible.append(chunk.id)
            continue
        if chunk.embedding_model != cfg.model_name:
            incompatible.append(chunk.id)
            continue
        if len(chunk.embedding) != cfg.dimensions:
            incompatible.append(chunk.id)
    return incompatible


__all__ = [
    "embed_document_chunks",
    "embed_rag_query",
    "detect_incompatible_chunks",
]
