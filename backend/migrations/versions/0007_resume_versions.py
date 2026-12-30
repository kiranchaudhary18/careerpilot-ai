"""Add resume_versions table for approved AI resume improvements and exports.

Revision ID: 0007_resume_versions
Revises: 0006_rag_enhancements
Create Date: 2026-12-28 02:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_resume_versions"
down_revision: str | Sequence[str] | None = "0006_rag_enhancements"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    jsonb_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "resume_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("parent_version_id", sa.String(length=36), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("version_type", sa.String(length=40), nullable=False),
        sa.Column("target_job_id", sa.String(length=36), nullable=True),
        sa.Column("section_name", sa.String(length=60), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("original_content", jsonb_type, nullable=True),
        sa.Column("generated_content", jsonb_type, nullable=False),
        sa.Column("change_summary", jsonb_type, nullable=False),
        sa.Column(
            "approval_status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("prompt_version", sa.String(length=120), nullable=False),
        sa.Column("input_token_count", sa.Integer(), nullable=True),
        sa.Column("output_token_count", sa.Integer(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "version_type IN ('section_improvement', 'bullet_points', 'summary', 'tailored_resume', 'cover_letter')",
            name="ck_resume_versions_type",
        ),
        sa.CheckConstraint(
            "approval_status IN ('pending', 'approved', 'rejected')",
            name="ck_resume_versions_approval_status",
        ),
        sa.ForeignKeyConstraint(["parent_version_id"], ["resume_versions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_job_id"], ["jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("resume_id", "version_number", name="uq_resume_versions_resume_num"),
    )
    op.create_index("ix_resume_versions_resume_id", "resume_versions", ["resume_id"], unique=False)
    op.create_index("ix_resume_versions_user_id", "resume_versions", ["user_id"], unique=False)
    op.create_index("ix_resume_versions_type", "resume_versions", ["version_type"], unique=False)
    op.create_index("ix_resume_versions_target_job_id", "resume_versions", ["target_job_id"], unique=False)
    op.create_index("ix_resume_versions_approval_status", "resume_versions", ["approval_status"], unique=False)
    op.create_index("ix_resume_versions_created_at", "resume_versions", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_resume_versions_created_at", table_name="resume_versions")
    op.drop_index("ix_resume_versions_approval_status", table_name="resume_versions")
    op.drop_index("ix_resume_versions_target_job_id", table_name="resume_versions")
    op.drop_index("ix_resume_versions_type", table_name="resume_versions")
    op.drop_index("ix_resume_versions_user_id", table_name="resume_versions")
    op.drop_index("ix_resume_versions_resume_id", table_name="resume_versions")
    op.drop_table("resume_versions")
