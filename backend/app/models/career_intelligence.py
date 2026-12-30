"""ORM models for Career Milestones, Proactive Recommendations, and Weekly Career Reviews."""

from datetime import date, datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

PortableJSON = JSON().with_variant(JSONB(), "postgresql")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CareerMilestone(Base):
    """User-owned career milestone (custom or linked to a roadmap task)."""

    __tablename__ = "career_milestones"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed')",
            name="ck_career_milestones_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    goal_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("career_goals.id", ondelete="SET NULL"), nullable=True
    )
    roadmap_task_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("roadmap_tasks.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(60), nullable=False, default="custom")
    status: Mapped[str] = mapped_column(
        String(20), index=True, nullable=False, default="pending", server_default="pending"
    )
    evidence: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )


class CareerRecommendation(Base):
    """Deduplicated proactive or mentor career recommendation scoped to a user."""

    __tablename__ = "career_recommendations"
    __table_args__ = (
        CheckConstraint(
            "priority IN ('high', 'medium', 'low')",
            name="ck_career_recommendations_priority",
        ),
        CheckConstraint(
            "status IN ('new', 'viewed', 'accepted', 'dismissed', 'completed')",
            name="ck_career_recommendations_status",
        ),
        UniqueConstraint("user_id", "dedup_key", name="uq_career_recs_user_dedup"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    goal_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("career_goals.id", ondelete="SET NULL"), nullable=True
    )
    dedup_key: Mapped[str] = mapped_column(String(200), nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    suggested_action: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_effort: Mapped[str] = mapped_column(String(80), nullable=False, default="2-4 hours")
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="rule_based")
    status: Mapped[str] = mapped_column(
        String(20), index=True, nullable=False, default="new", server_default="new"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )


class WeeklyCareerReview(Base):
    """Deduplicated weekly review pairing deterministic metrics with AI coaching."""

    __tablename__ = "weekly_career_reviews"
    __table_args__ = (
        UniqueConstraint("user_id", "period_start", "period_end", name="uq_weekly_review_user_period"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    period_start: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    metrics_snapshot: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    ai_summary: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
