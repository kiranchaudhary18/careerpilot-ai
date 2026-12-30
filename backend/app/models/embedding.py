"""pgvector-backed ResumeEmbedding and JobEmbedding ORM models."""

from datetime import datetime, timezone
from uuid import uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import get_settings
from app.db.base import Base

DEFAULT_EMBEDDING_DIM = get_settings().gemini_embedding_dimensions

# Native pgvector Vector(dim) on PostgreSQL; JSON fallback ONLY for isolated SQLite tests.
PortableVector = Vector(DEFAULT_EMBEDDING_DIM).with_variant(JSON(), "sqlite")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ResumeEmbedding(Base):
    """Stored vector embedding for a candidate's normalized resume profile."""

    __tablename__ = "resume_embeddings"
    __table_args__ = (
        UniqueConstraint("resume_id", name="uq_resume_embeddings_resume_id"),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    resume_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    embedding: Mapped[list[float]] = mapped_column(PortableVector, nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(120), nullable=False)
    embedding_dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    task_type: Mapped[str] = mapped_column(String(60), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    embedding_version: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )


class JobEmbedding(Base):
    """Stored vector embedding for a normalized job listing description."""

    __tablename__ = "job_embeddings"
    __table_args__ = (
        UniqueConstraint("job_id", name="uq_job_embeddings_job_id"),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    job_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    embedding: Mapped[list[float]] = mapped_column(PortableVector, nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(120), nullable=False)
    embedding_dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    task_type: Mapped[str] = mapped_column(String(60), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    embedding_version: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )
