"""Add career goals, roadmaps, phases, tasks, resources, schedules, progress, skills, and reports.

Revision ID: 0009_career_roadmap
Revises: 0008_interview_sessions
Create Date: 2026-12-28 04:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_career_roadmap"
down_revision: str | Sequence[str] | None = "0008_interview_sessions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    jsonb = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "career_goals",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("target_role", sa.String(length=200), nullable=False),
        sa.Column("current_experience_level", sa.String(length=20), nullable=False),
        sa.Column("current_skills", jsonb, nullable=False),
        sa.Column("target_skills", jsonb, nullable=False),
        sa.Column("weekly_hours", sa.Float(), nullable=False),
        sa.Column("target_completion_date", sa.Date(), nullable=True),
        sa.Column("preferred_language", sa.String(length=60), nullable=True),
        sa.Column("learning_preferences", jsonb, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("weekly_hours > 0 AND weekly_hours <= 80", name="ck_career_goals_weekly_hours"),
        sa.CheckConstraint(
            "current_experience_level IN ('beginner', 'basic', 'intermediate', 'advanced')",
            name="ck_career_goals_exp_level",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_career_goals_user_id", "career_goals", ["user_id"], unique=False)

    op.create_table(
        "career_roadmaps",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("goal_id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=True),
        sa.Column("job_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("target_role", sa.String(length=200), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("weekly_hours_budget", sa.Float(), nullable=False),
        sa.Column("total_estimated_hours", sa.Float(), nullable=False),
        sa.Column("estimated_weeks", sa.Integer(), nullable=False),
        sa.Column("assumptions", jsonb, nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("prompt_version", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["goal_id"], ["career_goals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_career_roadmaps_user_id", "career_roadmaps", ["user_id"], unique=False)
    op.create_index("ix_career_roadmaps_goal_id", "career_roadmaps", ["goal_id"], unique=False)
    op.create_index("ix_career_roadmaps_created_at", "career_roadmaps", ["created_at"], unique=False)

    op.create_table(
        "roadmap_phases",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("roadmap_id", sa.String(length=36), nullable=False),
        sa.Column("phase_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("learning_objectives", jsonb, nullable=False),
        sa.ForeignKeyConstraint(["roadmap_id"], ["career_roadmaps.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("roadmap_id", "phase_number", name="uq_roadmap_phases_num"),
    )
    op.create_index("ix_roadmap_phases_roadmap_id", "roadmap_phases", ["roadmap_id"], unique=False)

    op.create_table(
        "roadmap_tasks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("roadmap_id", sa.String(length=36), nullable=False),
        sa.Column("phase_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("task_order", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("difficulty", sa.String(length=20), nullable=False),
        sa.Column("estimated_hours", sa.Float(), nullable=False),
        sa.Column("prerequisites", jsonb, nullable=False),
        sa.Column("learning_objectives", jsonb, nullable=False),
        sa.Column("completion_criteria", sa.Text(), nullable=False),
        sa.Column("related_skills", jsonb, nullable=False),
        sa.Column("suggested_project", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending', 'in_progress', 'completed', 'skipped')", name="ck_roadmap_tasks_status"),
        sa.CheckConstraint("difficulty IN ('beginner', 'basic', 'intermediate', 'advanced')", name="ck_roadmap_tasks_difficulty"),
        sa.ForeignKeyConstraint(["phase_id"], ["roadmap_phases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["roadmap_id"], ["career_roadmaps.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_roadmap_tasks_roadmap_id", "roadmap_tasks", ["roadmap_id"], unique=False)
    op.create_index("ix_roadmap_tasks_phase_id", "roadmap_tasks", ["phase_id"], unique=False)
    op.create_index("ix_roadmap_tasks_user_id", "roadmap_tasks", ["user_id"], unique=False)
    op.create_index("ix_roadmap_tasks_status", "roadmap_tasks", ["status"], unique=False)

    op.create_table(
        "learning_resources",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("task_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("resource_type", sa.String(length=50), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("provider", sa.String(length=120), nullable=False),
        sa.Column("difficulty", sa.String(length=20), nullable=False),
        sa.Column("related_skill", sa.String(length=120), nullable=True),
        sa.Column("relevance_reason", sa.Text(), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["roadmap_tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_resources_user_id", "learning_resources", ["user_id"], unique=False)
    op.create_index("ix_learning_resources_task_id", "learning_resources", ["task_id"], unique=False)
    op.create_index("ix_learning_resources_related_skill", "learning_resources", ["related_skill"], unique=False)

    op.create_table(
        "learning_schedules",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("roadmap_id", sa.String(length=36), nullable=False),
        sa.Column("task_id", sa.String(length=36), nullable=True),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("planned_hours", sa.Float(), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("is_rest_day", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default=sa.text("'scheduled'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("priority IN ('high', 'medium', 'low')", name="ck_learning_schedules_priority"),
        sa.CheckConstraint("status IN ('scheduled', 'completed', 'overdue', 'rescheduled')", name="ck_learning_schedules_status"),
        sa.ForeignKeyConstraint(["roadmap_id"], ["career_roadmaps.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["roadmap_tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_schedules_user_id", "learning_schedules", ["user_id"], unique=False)
    op.create_index("ix_learning_schedules_roadmap_id", "learning_schedules", ["roadmap_id"], unique=False)
    op.create_index("ix_learning_schedules_task_id", "learning_schedules", ["task_id"], unique=False)
    op.create_index("ix_learning_schedules_scheduled_date", "learning_schedules", ["scheduled_date"], unique=False)

    op.create_table(
        "learning_progress",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("roadmap_id", sa.String(length=36), nullable=False),
        sa.Column("task_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("actual_hours_spent", sa.Float(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending', 'in_progress', 'completed', 'skipped')", name="ck_learning_progress_status"),
        sa.CheckConstraint("actual_hours_spent >= 0", name="ck_learning_progress_hours_nonneg"),
        sa.ForeignKeyConstraint(["roadmap_id"], ["career_roadmaps.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["roadmap_tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", name="uq_learning_progress_task_id"),
    )
    op.create_index("ix_learning_progress_user_id", "learning_progress", ["user_id"], unique=False)
    op.create_index("ix_learning_progress_roadmap_id", "learning_progress", ["roadmap_id"], unique=False)
    op.create_index("ix_learning_progress_task_id", "learning_progress", ["task_id"], unique=False)

    op.create_table(
        "skill_progress",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("skill_name", sa.String(length=120), nullable=False),
        sa.Column("initial_proficiency", sa.String(length=20), nullable=False),
        sa.Column("self_reported_proficiency", sa.String(length=20), nullable=False),
        sa.Column("ai_assessed_level", sa.String(length=20), nullable=True),
        sa.Column("ai_evidence", jsonb, nullable=False),
        sa.Column("related_completed_tasks", jsonb, nullable=False),
        sa.Column("related_projects", jsonb, nullable=False),
        sa.Column("related_interview_avg_score", sa.Float(), nullable=True),
        sa.Column("last_updated", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("initial_proficiency IN ('beginner', 'basic', 'intermediate', 'advanced')", name="ck_skill_progress_initial"),
        sa.CheckConstraint("self_reported_proficiency IN ('beginner', 'basic', 'intermediate', 'advanced')", name="ck_skill_progress_self_reported"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "skill_name", name="uq_skill_progress_user_skill"),
    )
    op.create_index("ix_skill_progress_user_id", "skill_progress", ["user_id"], unique=False)
    op.create_index("ix_skill_progress_skill_name", "skill_progress", ["skill_name"], unique=False)

    op.create_table(
        "career_progress_reports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("roadmap_id", sa.String(length=36), nullable=True),
        sa.Column("snapshot_metrics", jsonb, nullable=False),
        sa.Column("ai_analysis", jsonb, nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("prompt_version", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["roadmap_id"], ["career_roadmaps.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_career_progress_reports_user_id", "career_progress_reports", ["user_id"], unique=False)
    op.create_index("ix_career_progress_reports_roadmap_id", "career_progress_reports", ["roadmap_id"], unique=False)
    op.create_index("ix_career_progress_reports_created_at", "career_progress_reports", ["created_at"], unique=False)


def downgrade() -> None:
    for tbl in (
        "career_progress_reports",
        "skill_progress",
        "learning_progress",
        "learning_schedules",
        "learning_resources",
        "roadmap_tasks",
        "roadmap_phases",
        "career_roadmaps",
        "career_goals",
    ):
        op.drop_table(tbl)
