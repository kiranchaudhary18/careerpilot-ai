"""ORM models for Career Goals, Personalized Roadmaps, Schedules, Progress, and Skill Mastery."""

from datetime import date, datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

PortableJSON = JSON().with_variant(JSONB(), "postgresql")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CareerGoal(Base):
    """User-owned career goal definition driving roadmap personalization."""

    __tablename__ = "career_goals"
    __table_args__ = (
        CheckConstraint("weekly_hours > 0 AND weekly_hours <= 80", name="ck_career_goals_weekly_hours"),
        CheckConstraint(
            "current_experience_level IN ('beginner', 'basic', 'intermediate', 'advanced')",
            name="ck_career_goals_exp_level",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_role: Mapped[str] = mapped_column(String(200), nullable=False)
    current_experience_level: Mapped[str] = mapped_column(String(20), nullable=False, default="beginner")
    current_skills: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    target_skills: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    weekly_hours: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    target_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(60), nullable=True)
    learning_preferences: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    roadmaps: Mapped[list["CareerRoadmap"]] = relationship(
        back_populates="goal",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class CareerRoadmap(Base):
    """Versioned 5-phase AI-generated roadmap linked to a CareerGoal."""

    __tablename__ = "career_roadmaps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    goal_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("career_goals.id", ondelete="CASCADE"), index=True, nullable=False
    )
    resume_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True
    )
    job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    target_role: Mapped[str] = mapped_column(String(200), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    weekly_hours_budget: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    total_estimated_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_weeks: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    assumptions: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    goal: Mapped["CareerGoal"] = relationship(back_populates="roadmaps")
    phases: Mapped[list["RoadmapPhase"]] = relationship(
        back_populates="roadmap",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="RoadmapPhase.phase_number.asc()",
    )


class RoadmapPhase(Base):
    """Single roadmap phase (1=Foundation .. 5=Interview Preparation)."""

    __tablename__ = "roadmap_phases"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "phase_number", name="uq_roadmap_phases_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    roadmap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("career_roadmaps.id", ondelete="CASCADE"), index=True, nullable=False
    )
    phase_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    learning_objectives: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)

    roadmap: Mapped["CareerRoadmap"] = relationship(back_populates="phases")
    tasks: Mapped[list["RoadmapTask"]] = relationship(
        back_populates="phase",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="RoadmapTask.task_order.asc()",
    )


class RoadmapTask(Base):
    """Actionable learning task inside a RoadmapPhase."""

    __tablename__ = "roadmap_tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'skipped')",
            name="ck_roadmap_tasks_status",
        ),
        CheckConstraint(
            "difficulty IN ('beginner', 'basic', 'intermediate', 'advanced')",
            name="ck_roadmap_tasks_difficulty",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    roadmap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("career_roadmaps.id", ondelete="CASCADE"), index=True, nullable=False
    )
    phase_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("roadmap_phases.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    task_order: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(60), nullable=False, default="learning")
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="beginner")
    estimated_hours: Mapped[float] = mapped_column(Float, nullable=False, default=2.0)
    prerequisites: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    learning_objectives: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    completion_criteria: Mapped[str] = mapped_column(Text, nullable=False, default="")
    related_skills: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    suggested_project: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), index=True, nullable=False, default="pending", server_default="pending"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    phase: Mapped["RoadmapPhase"] = relationship(back_populates="tasks")
    progress: Mapped["LearningProgress | None"] = relationship(
        back_populates="task",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class LearningResource(Base):
    """Verified learning resource linked to a skill or RoadmapTask (never fabricated URLs)."""

    __tablename__ = "learning_resources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True
    )
    task_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("roadmap_tasks.id", ondelete="CASCADE"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    provider: Mapped[str] = mapped_column(String(120), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="beginner")
    related_skill: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    relevance_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)


class LearningSchedule(Base):
    """Scheduled daily/weekly learning slot respecting user's available study hours."""

    __tablename__ = "learning_schedules"
    __table_args__ = (
        CheckConstraint(
            "priority IN ('high', 'medium', 'low')",
            name="ck_learning_schedules_priority",
        ),
        CheckConstraint(
            "status IN ('scheduled', 'completed', 'overdue', 'rescheduled')",
            name="ck_learning_schedules_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    roadmap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("career_roadmaps.id", ondelete="CASCADE"), index=True, nullable=False
    )
    task_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("roadmap_tasks.id", ondelete="CASCADE"), index=True, nullable=True
    )
    scheduled_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    planned_hours: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    is_rest_day: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="scheduled", server_default="scheduled"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )


class LearningProgress(Base):
    """Unique progress record for a single RoadmapTask (prevents duplicate submissions)."""

    __tablename__ = "learning_progress"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'skipped')",
            name="ck_learning_progress_status",
        ),
        CheckConstraint("actual_hours_spent >= 0", name="ck_learning_progress_hours_nonneg"),
        UniqueConstraint("task_id", name="uq_learning_progress_task_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    roadmap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("career_roadmaps.id", ondelete="CASCADE"), index=True, nullable=False
    )
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("roadmap_tasks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    actual_hours_spent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    task: Mapped["RoadmapTask"] = relationship(back_populates="progress")


class SkillProgress(Base):
    """Skill mastery tracker separating self-reported proficiency from AI-assessed evidence."""

    __tablename__ = "skill_progress"
    __table_args__ = (
        CheckConstraint(
            "initial_proficiency IN ('beginner', 'basic', 'intermediate', 'advanced')",
            name="ck_skill_progress_initial",
        ),
        CheckConstraint(
            "self_reported_proficiency IN ('beginner', 'basic', 'intermediate', 'advanced')",
            name="ck_skill_progress_self_reported",
        ),
        UniqueConstraint("user_id", "skill_name", name="uq_skill_progress_user_skill"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    initial_proficiency: Mapped[str] = mapped_column(String(20), nullable=False, default="beginner")
    self_reported_proficiency: Mapped[str] = mapped_column(String(20), nullable=False, default="beginner")
    ai_assessed_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    ai_evidence: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    related_completed_tasks: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    related_projects: Mapped[list[str]] = mapped_column(PortableJSON, nullable=False, default=list)
    related_interview_avg_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )


class CareerProgressReport(Base):
    """Persisted AI progress analysis paired with deterministic DB snapshot metrics."""

    __tablename__ = "career_progress_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    roadmap_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("career_roadmaps.id", ondelete="CASCADE"), index=True, nullable=True
    )
    snapshot_metrics: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    ai_analysis: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False, default=_utc_now)
