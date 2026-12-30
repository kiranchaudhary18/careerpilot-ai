"""Add composite performance indexes for hot user-scoped queries.

Revision ID: 0011_perf_indexes
Revises: 0010_career_intelligence
Create Date: 2026-12-28 06:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0011_perf_indexes"
down_revision: str | Sequence[str] | None = "0010_career_intelligence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_resumes_user_created", "resumes", ["user_id", "created_at"], unique=False)
    op.create_index(
        "ix_resume_analyses_lookup",
        "resume_analyses",
        ["resume_id", "user_id", "processing_status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_job_matches_user_score",
        "job_matches",
        ["user_id", "overall_score"],
        unique=False,
    )
    op.create_index(
        "ix_interview_sessions_user_status_created",
        "interview_sessions",
        ["user_id", "status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_roadmap_tasks_roadmap_status",
        "roadmap_tasks",
        ["roadmap_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_career_recommendations_user_status",
        "career_recommendations",
        ["user_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_career_recommendations_user_status", table_name="career_recommendations")
    op.drop_index("ix_roadmap_tasks_roadmap_status", table_name="roadmap_tasks")
    op.drop_index("ix_interview_sessions_user_status_created", table_name="interview_sessions")
    op.drop_index("ix_job_matches_user_score", table_name="job_matches")
    op.drop_index("ix_resume_analyses_lookup", table_name="resume_analyses")
    op.drop_index("ix_resumes_user_created", table_name="resumes")
