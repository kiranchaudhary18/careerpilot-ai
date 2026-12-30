"""Secure resume file upload, validation, listing, and deletion services."""

import logging
import os
import re
import zipfile
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    AppException,
    BadRequestError,
    NotFoundError,
    PayloadTooLargeError,
)
from app.models.resume import Resume
from app.models.user import User

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
PDF_MAGIC = b"%PDF-"
DOCX_ZIP_MAGIC = b"PK\x03\x04"
DOCX_REQUIRED_MEMBERS = {"[Content_Types].xml", "word/document.xml"}
CHUNK_SIZE = 65536  # 64 KB chunks to avoid loading large files into RAM
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


def _sanitize_original_filename(raw_name: str | None) -> str:
    """Strip directory components and control characters from an uploaded filename."""
    if not raw_name:
        raise BadRequestError("Filename is required")
    if ".." in raw_name.replace("\\", "/").split("/"):
        raise BadRequestError("Invalid filename")

    base = Path(raw_name.replace("\\", "/")).name
    base = _CONTROL_CHARS_RE.sub("", base).strip()
    if not base or base in {".", ".."}:
        raise BadRequestError("Invalid filename")
    return base[:255]


def _validate_actual_file_format(file_path: Path, extension: str) -> None:
    """Inspect magic bytes (and ZIP structure for DOCX) rather than trusting MIME type."""
    if extension == ".pdf":
        with file_path.open("rb") as fh:
            header = fh.read(len(PDF_MAGIC))
        if header != PDF_MAGIC:
            raise BadRequestError("Invalid PDF file format")
        return

    if extension == ".docx":
        with file_path.open("rb") as fh:
            header = fh.read(len(DOCX_ZIP_MAGIC))
        if header != DOCX_ZIP_MAGIC:
            raise BadRequestError("Invalid DOCX file format")
        try:
            settings = get_settings()
            max_uncompressed = settings.max_docx_uncompressed_mb * 1024 * 1024
            with zipfile.ZipFile(file_path, "r") as archive:
                infos = archive.infolist()
                if len(infos) > settings.max_docx_entries:
                    raise BadRequestError("DOCX archive contains too many entries")
                total_uncompressed = sum(info.file_size for info in infos)
                if total_uncompressed > max_uncompressed:
                    raise BadRequestError("DOCX archive uncompressed size exceeds safety limit")
                names = {info.filename for info in infos}
                if not DOCX_REQUIRED_MEMBERS.issubset(names):
                    raise BadRequestError(
                        "Uploaded file is not a valid DOCX document"
                    )
        except zipfile.BadZipFile as exc:
            raise BadRequestError("Invalid or corrupted DOCX file") from exc
        return

    raise BadRequestError("Only PDF and DOCX files are supported")


def _safe_resolve_under(base_dir: Path, relative_or_name: str) -> Path:
    """Resolve a target path and verify it stays strictly within base_dir."""
    resolved_base = base_dir.resolve()
    candidate = (resolved_base / relative_or_name).resolve()
    if not candidate.is_relative_to(resolved_base) or candidate == resolved_base:
        raise BadRequestError("Invalid storage path")
    return candidate


def _cleanup_file(path: Path | None) -> None:
    """Best-effort removal of a file path if it exists."""
    if path is None:
        return
    try:
        if path.exists():
            path.unlink()
    except OSError:
        logger.warning("Failed to remove temporary or orphaned resume file")


async def upload_resume_file(
    db: Session,
    user: User,
    upload: UploadFile,
) -> Resume:
    """Stream, validate, persist to disk, and store metadata for a user resume."""
    settings = get_settings()
    safe_name = _sanitize_original_filename(upload.filename)
    extension = Path(safe_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise BadRequestError("Only PDF (.pdf) and DOCX (.docx) files are allowed")

    storage_dir = settings.resolved_storage_dir
    try:
        storage_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.exception("Unable to create resume storage directory")
        raise AppException("File storage is currently unavailable", status_code=500) from exc

    stored_filename = f"{uuid4()}{extension}"
    temp_filename = f".tmp-{uuid4()}{extension}"
    temp_path = _safe_resolve_under(storage_dir, temp_filename)
    final_path = _safe_resolve_under(storage_dir, stored_filename)
    max_bytes = settings.max_upload_size_bytes

    total_size = 0
    try:
        with temp_path.open("wb") as out_file:
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > max_bytes:
                    raise PayloadTooLargeError(
                        f"File exceeds the maximum allowed size of {settings.max_upload_size_mb} MB"
                    )
                out_file.write(chunk)

        if total_size == 0:
            raise BadRequestError("Uploaded file is empty")

        _validate_actual_file_format(temp_path, extension)
        os.replace(temp_path, final_path)
    except AppException:
        _cleanup_file(temp_path)
        raise
    except OSError as exc:
        _cleanup_file(temp_path)
        logger.exception("Storage write error while saving resume")
        raise AppException("Failed to store uploaded file", status_code=500) from exc
    finally:
        await upload.close()

    relative_path = f"{settings.storage_dir.rstrip('/')}/{stored_filename}"
    resume = Resume(
        user_id=user.id,
        original_filename=safe_name,
        stored_filename=stored_filename,
        file_path=relative_path,
        file_type=extension.lstrip("."),
        file_size=total_size,
        upload_status="uploaded",
    )
    db.add(resume)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        _cleanup_file(final_path)
        logger.exception("Database error while saving resume metadata")
        raise AppException("Failed to save resume metadata", status_code=500) from exc

    db.refresh(resume)
    return resume


def list_user_resumes(db: Session, user: User) -> list[Resume]:
    """Return all resumes belonging to the authenticated user, newest first."""
    stmt = (
        select(Resume)
        .where(Resume.user_id == user.id)
        .order_by(Resume.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def get_user_resume_by_id(db: Session, user: User, resume_id: str) -> Resume:
    """Fetch a single resume owned by the authenticated user."""
    stmt = select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
    resume = db.execute(stmt).scalar_one_or_none()
    if resume is None:
        raise NotFoundError("Resume not found")
    return resume


def delete_user_resume(db: Session, user: User, resume_id: str) -> None:
    """Delete a resume record owned by the user and remove its physical file."""
    settings = get_settings()
    resume = get_user_resume_by_id(db, user, resume_id)
    stored_filename = resume.stored_filename

    db.delete(resume)
    db.commit()

    try:
        physical_path = _safe_resolve_under(settings.resolved_storage_dir, stored_filename)
        _cleanup_file(physical_path)
    except BadRequestError:
        logger.warning("Skipped physical deletion due to invalid stored filename")
