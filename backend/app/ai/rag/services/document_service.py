"""User-owned document upload, deduplication, listing, reprocessing, and deletion."""

import hashlib
import logging
import os
import re
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag.config import ALLOWED_DOCUMENT_EXTENSIONS, ALLOWED_DOCUMENT_TYPES
from app.ai.rag.document_loader import validate_document_file_format
from app.ai.rag.ingestion import ingest_document
from app.ai.services.embedding_service import GeminiEmbeddingService
from app.core.config import get_settings
from app.core.exceptions import (
    AppException,
    BadRequestError,
    ConflictError,
    NotFoundError,
    PayloadTooLargeError,
)
from app.models.document import Document, DocumentChunk
from app.models.user import User

logger = logging.getLogger(__name__)

CHUNK_SIZE = 65536
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def _sanitize_filename(raw_name: str | None) -> str:
    if not raw_name:
        raise BadRequestError("Filename is required")
    if ".." in raw_name.replace("\\", "/").split("/"):
        raise BadRequestError("Invalid filename")
    cleaned = _CONTROL_RE.sub("", Path(raw_name.replace("\\", "/")).name).strip()
    if not cleaned or cleaned in {".", ".."}:
        raise BadRequestError("Invalid filename")
    return cleaned[:255]


def _cleanup(path: Path | None) -> None:
    if path is None:
        return
    try:
        if path.exists():
            path.unlink()
    except OSError:
        logger.warning("Failed to remove temporary knowledge file")


def get_user_document(db: Session, user: User, document_id: str) -> Document:
    doc = db.execute(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Document not found")
    return doc


def validate_owned_document_ids(
    db: Session,
    user: User,
    document_ids: list[str] | None,
) -> list[str] | None:
    """Verify every requested document_id belongs to the authenticated user."""
    if not document_ids:
        return None
    unique_ids = list(dict.fromkeys(document_ids))
    owned_ids = set(
        db.execute(
            select(Document.id).where(
                Document.user_id == user.id,
                Document.id.in_(unique_ids),
            )
        )
        .scalars()
        .all()
    )
    missing = [doc_id for doc_id in unique_ids if doc_id not in owned_ids]
    if missing:
        raise NotFoundError("One or more selected documents were not found")
    return unique_ids


def list_document_chunks(
    db: Session,
    user: User,
    document_id: str,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[DocumentChunk], int]:
    """Return paginated chunks belonging strictly to an authenticated user's document."""
    doc = get_user_document(db, user, document_id)
    stmt = (
        select(DocumentChunk)
        .where(
            DocumentChunk.document_id == doc.id,
            DocumentChunk.user_id == user.id,
        )
        .order_by(DocumentChunk.chunk_index.asc())
    )
    all_chunks = list(db.execute(stmt).scalars().all())
    total = len(all_chunks)
    start = (page - 1) * page_size
    return all_chunks[start : start + page_size], total


def list_user_documents(
    db: Session,
    user: User,
    *,
    document_type: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Document], int]:
    stmt = select(Document).where(Document.user_id == user.id)
    if document_type:
        stmt = stmt.where(Document.document_type == document_type)
    stmt = stmt.order_by(Document.created_at.desc())
    all_rows = list(db.execute(stmt).scalars().all())
    total = len(all_rows)
    start = (page - 1) * page_size
    return all_rows[start : start + page_size], total


async def upload_and_ingest_document(
    db: Session,
    user: User,
    upload: UploadFile,
    *,
    document_type: str = "other",
    embedding_service: GeminiEmbeddingService | None = None,
) -> Document:
    """Stream, hash-deduplicate, validate, save, and ingest a user knowledge document."""
    settings = get_settings()
    if document_type not in ALLOWED_DOCUMENT_TYPES:
        raise BadRequestError(
            f"Invalid document_type. Allowed: {', '.join(sorted(ALLOWED_DOCUMENT_TYPES))}"
        )

    safe_name = _sanitize_filename(upload.filename)
    extension = Path(safe_name).suffix.lower()
    if extension not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise BadRequestError("Only PDF (.pdf), DOCX (.docx), and TXT (.txt) files are supported")

    storage_dir = settings.resolved_rag_storage_dir
    storage_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid4()}{extension}"
    temp_path = (storage_dir / f".tmp-{uuid4()}{extension}").resolve()
    final_path = (storage_dir / stored_filename).resolve()
    if not final_path.is_relative_to(storage_dir):
        raise BadRequestError("Invalid storage path")

    hasher = hashlib.sha256()
    total_size = 0
    max_bytes = settings.max_upload_size_bytes

    try:
        with temp_path.open("wb") as fh:
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > max_bytes:
                    raise PayloadTooLargeError(
                        f"File exceeds maximum size of {settings.max_upload_size_mb} MB"
                    )
                hasher.update(chunk)
                fh.write(chunk)

        if total_size == 0:
            raise BadRequestError("Uploaded document is empty")

        validate_document_file_format(temp_path, extension)
        file_hash = hasher.hexdigest()

        # Duplicate detection avoids re-storing & re-embedding identical files for same user.
        existing = db.execute(
            select(Document).where(Document.user_id == user.id, Document.file_hash == file_hash)
        ).scalar_one_or_none()
        if existing is not None:
            _cleanup(temp_path)
            raise ConflictError(
                f"This document has already been uploaded (document_id={existing.id})."
            )

        os.replace(temp_path, final_path)
    except AppException:
        _cleanup(temp_path)
        raise
    except OSError as exc:
        _cleanup(temp_path)
        raise AppException("Failed to save document to storage", status_code=500) from exc
    finally:
        await upload.close()

    document = Document(
        user_id=user.id,
        filename=safe_name,
        stored_filename=stored_filename,
        document_type=document_type,
        file_path=f"{settings.rag_storage_dir.rstrip('/')}/{stored_filename}",
        file_hash=file_hash,
        file_type=extension.lstrip("."),
        file_size=total_size,
        processing_status="pending",
        total_chunks=0,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    try:
        return ingest_document(
            db,
            document,
            embedding_service=embedding_service,
            reprocess=False,
        )
    except Exception:
        # Leave document row marked failed for observability/reprocessing; keep file on disk.
        raise


def reprocess_user_document(
    db: Session,
    user: User,
    document_id: str,
    *,
    embedding_service: GeminiEmbeddingService | None = None,
) -> Document:
    doc = get_user_document(db, user, document_id)
    return ingest_document(
        db,
        doc,
        embedding_service=embedding_service,
        reprocess=True,
    )


def delete_user_document(db: Session, user: User, document_id: str) -> None:
    settings = get_settings()
    doc = get_user_document(db, user, document_id)
    stored = Path(doc.stored_filename).name
    db.delete(doc)
    db.commit()

    file_path = (settings.resolved_rag_storage_dir / stored).resolve()
    if file_path.is_relative_to(settings.resolved_rag_storage_dir):
        _cleanup(file_path)
