"""Add resume_analyses table with PostgreSQL JSONB support.

Revision ID: 0002_resume_analyses
Revises: 0001_initial_schema
Create Date: 2026-12-28 00:05:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002_resume_analyses"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    jsonb_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "resume_analyses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("overall_score", sa.Integer(), nullable=True),
        sa.Column("category_scores", jsonb_type, nullable=True),
        sa.Column("extracted_resume_data", jsonb_type, nullable=True),
        sa.Column("analysis_result", jsonb_type, nullable=True),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("prompt_version", sa.String(length=120), nullable=False),
        sa.Column("input_token_count", sa.Integer(), nullable=True),
        sa.Column("output_token_count", sa.Integer(), nullable=True),
        sa.Column(
            "processing_status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'processing'"),
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "overall_score IS NULL OR (overall_score >= 0 AND overall_score <= 100)",
            name="ck_resume_analyses_overall_score_range",
        ),
        sa.CheckConstraint(
            "processing_status IN ('processing', 'completed', 'failed')",
            name="ck_resume_analyses_status",
        ),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_resume_analyses_resume_id", "resume_analyses", ["resume_id"], unique=False
    )
    op.create_index(
        "ix_resume_analyses_user_id", "resume_analyses", ["user_id"], unique=False
    )
    op.create_index(
        "ix_resume_analyses_processing_status",
        "resume_analyses",
        ["processing_status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_resume_analyses_processing_status", table_name="resume_analyses")
    op.drop_index("ix_resume_analyses_user_id", table_name="resume_analyses")
    op.drop_index("ix_resume_analyses_resume_id", table_name="resume_analyses")
    op.drop_table("resume_analyses")
