"""Document chunk ingestion pipeline (extract -> clean -> chunk -> batch embed -> store)."""

import logging
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.ai.rag.chunking import split_pages_into_chunks
from app.ai.rag.document_loader import load_document_pages
from app.ai.rag.services.embedding_service import embed_document_chunks
from app.ai.services.embedding_service import GeminiEmbeddingService, get_embedding_config
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.models.document import Document, DocumentChunk

logger = logging.getLogger(__name__)


def ingest_document(
    db: Session,
    document: Document,
    *,
    embedding_service: GeminiEmbeddingService | None = None,
    reprocess: bool = False,
) -> Document:
    """Extract pages, chunk text, generate batch embeddings, and store DocumentChunks."""
    settings = get_settings()
    file_path = (settings.resolved_rag_storage_dir / Path(document.stored_filename).name).resolve()
    if not file_path.is_relative_to(settings.resolved_rag_storage_dir):
        raise AppException("Invalid stored document path", status_code=400)

    document.processing_status = "processing"
    document.error_message = None
    db.add(document)
    db.commit()

    try:
        extension = Path(document.filename).suffix.lower()
        pages = load_document_pages(file_path, extension, document.filename)
        chunks = split_pages_into_chunks(pages, document_type=document.document_type)

        emb_cfg = embedding_service.config if embedding_service else get_embedding_config("job")
        should_embed = embedding_service is not None or emb_cfg.is_configured

        embeddings = None
        if should_embed and chunks:
            embeddings = embed_document_chunks(
                [c.content for c in chunks],
                embedding_service=embedding_service,
            )

        if reprocess:
            db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))

        for idx, chunk in enumerate(chunks):
            emb = embeddings[idx] if embeddings is not None else None
            db.add(
                DocumentChunk(
                    document_id=document.id,
                    user_id=document.user_id,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    start_position=chunk.start_position,
                    end_position=chunk.end_position,
                    content=chunk.content,
                    embedding=emb.vector if emb is not None else None,
                    embedding_model=emb.model_name if emb is not None else None,
                    token_count=chunk.token_count,
                    chunk_metadata=chunk.metadata,
                )
            )

        document.total_pages = max((p.page_number for p in pages), default=0) if pages else 0
        document.total_chunks = len(chunks)
        document.processing_status = "completed"
        document.error_message = None
        db.add(document)
        db.commit()
        db.refresh(document)
        return document

    except AppException as exc:
        db.rollback()
        document.processing_status = "failed"
        document.error_message = exc.message
        db.add(document)
        db.commit()
        raise
    except Exception:
        db.rollback()
        logger.exception("Unexpected error ingesting RAG document")
        document.processing_status = "failed"
        document.error_message = "Document processing failed unexpectedly"
        db.add(document)
        db.commit()
        raise AppException("Document processing failed unexpectedly", status_code=500)
