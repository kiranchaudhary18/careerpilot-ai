"""Add career_milestones, career_recommendations, and weekly_career_reviews tables.

Revision ID: 0010_career_intelligence
Revises: 0009_career_roadmap
Create Date: 2026-12-28 05:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010_career_intelligence"
down_revision: str | Sequence[str] | None = "0009_career_roadmap"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    jsonb = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "career_milestones",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("goal_id", sa.String(length=36), nullable=True),
        sa.Column("roadmap_task_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("evidence", jsonb, nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending', 'in_progress', 'completed')", name="ck_career_milestones_status"),
        sa.ForeignKeyConstraint(["goal_id"], ["career_goals.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["roadmap_task_id"], ["roadmap_tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_career_milestones_user_id", "career_milestones", ["user_id"], unique=False)
    op.create_index("ix_career_milestones_status", "career_milestones", ["status"], unique=False)

    op.create_table(
        "career_recommendations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("goal_id", sa.String(length=36), nullable=True),
        sa.Column("dedup_key", sa.String(length=200), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("supporting_evidence", jsonb, nullable=False),
        sa.Column("suggested_action", sa.Text(), nullable=False),
        sa.Column("estimated_effort", sa.String(length=80), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default=sa.text("'new'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("priority IN ('high', 'medium', 'low')", name="ck_career_recommendations_priority"),
        sa.CheckConstraint(
            "status IN ('new', 'viewed', 'accepted', 'dismissed', 'completed')",
            name="ck_career_recommendations_status",
        ),
        sa.ForeignKeyConstraint(["goal_id"], ["career_goals.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "dedup_key", name="uq_career_recs_user_dedup"),
    )
    op.create_index("ix_career_recommendations_user_id", "career_recommendations", ["user_id"], unique=False)
    op.create_index("ix_career_recommendations_category", "career_recommendations", ["category"], unique=False)
    op.create_index("ix_career_recommendations_status", "career_recommendations", ["status"], unique=False)
    op.create_index("ix_career_recommendations_created_at", "career_recommendations", ["created_at"], unique=False)

    op.create_table(
        "weekly_career_reviews",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("metrics_snapshot", jsonb, nullable=False),
        sa.Column("ai_summary", jsonb, nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("prompt_version", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "period_start", "period_end", name="uq_weekly_review_user_period"),
    )
    op.create_index("ix_weekly_career_reviews_user_id", "weekly_career_reviews", ["user_id"], unique=False)
    op.create_index("ix_weekly_career_reviews_period_start", "weekly_career_reviews", ["period_start"], unique=False)


def downgrade() -> None:
    op.drop_table("weekly_career_reviews")
    op.drop_table("career_recommendations")
    op.drop_table("career_milestones")
