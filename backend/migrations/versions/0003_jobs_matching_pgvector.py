"""Enable pgvector and add jobs, embeddings, saved_jobs, job_matches, and users.is_admin.

Revision ID: 0003_jobs_matching_pgvector
Revises: 0002_resume_analyses
Create Date: 2026-12-28 00:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003_jobs_matching_pgvector"
down_revision: str | Sequence[str] | None = "0002_resume_analyses"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EMBEDDING_DIM = 768


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    jsonb_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
    vector_type = Vector(EMBEDDING_DIM) if is_pg else sa.JSON()

    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Add is_admin flag non-destructively (defaults false for all existing users).
    op.add_column(
        "users",
        sa.Column(
            "is_admin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    op.create_table(
        "jobs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("company_name", sa.String(length=200), nullable=False),
        sa.Column("company_description", sa.Text(), nullable=True),
        sa.Column("location", sa.String(length=200), nullable=False),
        sa.Column("employment_type", sa.String(length=60), nullable=False),
        sa.Column("experience_min", sa.Float(), nullable=True),
        sa.Column("experience_max", sa.Float(), nullable=True),
        sa.Column("salary_min", sa.Integer(), nullable=True),
        sa.Column("salary_max", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("responsibilities", jsonb_type, nullable=False),
        sa.Column("required_skills", jsonb_type, nullable=False),
        sa.Column("preferred_skills", jsonb_type, nullable=False),
        sa.Column("education_requirements", sa.Text(), nullable=True),
        sa.Column("job_url", sa.String(length=500), nullable=True),
        sa.Column(
            "source",
            sa.String(length=100),
            nullable=False,
            server_default=sa.text("'admin'"),
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "experience_min IS NULL OR experience_min >= 0",
            name="ck_jobs_exp_min_nonneg",
        ),
        sa.CheckConstraint(
            "experience_max IS NULL OR experience_min IS NULL OR experience_max >= experience_min",
            name="ck_jobs_exp_range",
        ),
        sa.CheckConstraint(
            "salary_min IS NULL OR salary_min >= 0",
            name="ck_jobs_salary_min_nonneg",
        ),
        sa.CheckConstraint(
            "salary_max IS NULL OR salary_min IS NULL OR salary_max >= salary_min",
            name="ck_jobs_salary_range",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_jobs_title", "jobs", ["title"], unique=False)
    op.create_index("ix_jobs_company_name", "jobs", ["company_name"], unique=False)
    op.create_index("ix_jobs_location", "jobs", ["location"], unique=False)
    op.create_index("ix_jobs_employment_type", "jobs", ["employment_type"], unique=False)
    op.create_index("ix_jobs_is_active", "jobs", ["is_active"], unique=False)

    op.create_table(
        "saved_jobs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "job_id", name="uq_saved_jobs_user_job"),
    )
    op.create_index("ix_saved_jobs_user_id", "saved_jobs", ["user_id"], unique=False)
    op.create_index("ix_saved_jobs_job_id", "saved_jobs", ["job_id"], unique=False)

    op.create_table(
        "resume_embeddings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("embedding", vector_type, nullable=False),
        sa.Column("embedding_model", sa.String(length=120), nullable=False),
        sa.Column("embedding_dimensions", sa.Integer(), nullable=False),
        sa.Column("task_type", sa.String(length=60), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("embedding_version", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("resume_id", name="uq_resume_embeddings_resume_id"),
    )
    op.create_index(
        "ix_resume_embeddings_resume_id", "resume_embeddings", ["resume_id"], unique=False
    )
    op.create_index(
        "ix_resume_embeddings_user_id", "resume_embeddings", ["user_id"], unique=False
    )
    op.create_index(
        "ix_resume_embeddings_content_hash",
        "resume_embeddings",
        ["content_hash"],
        unique=False,
    )

    op.create_table(
        "job_embeddings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("embedding", vector_type, nullable=False),
        sa.Column("embedding_model", sa.String(length=120), nullable=False),
        sa.Column("embedding_dimensions", sa.Integer(), nullable=False),
        sa.Column("task_type", sa.String(length=60), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("embedding_version", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", name="uq_job_embeddings_job_id"),
    )
    op.create_index(
        "ix_job_embeddings_job_id", "job_embeddings", ["job_id"], unique=False
    )
    op.create_index(
        "ix_job_embeddings_content_hash",
        "job_embeddings",
        ["content_hash"],
        unique=False,
    )

    if is_pg:
        # HNSW index aligned with pgvector cosine distance operator (<=>).
        op.execute(
            "CREATE INDEX ix_job_embeddings_hnsw ON job_embeddings "
            "USING hnsw (embedding vector_cosine_ops)"
        )

    op.create_table(
        "job_matches",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("semantic_score", sa.Float(), nullable=False),
        sa.Column("skill_score", sa.Float(), nullable=False),
        sa.Column("experience_score", sa.Float(), nullable=False),
        sa.Column("education_score", sa.Float(), nullable=False),
        sa.Column("preference_score", sa.Float(), nullable=False),
        sa.Column("matching_skills", jsonb_type, nullable=False),
        sa.Column("missing_skills", jsonb_type, nullable=False),
        sa.Column("explanation", jsonb_type, nullable=False),
        sa.Column("embedding_model", sa.String(length=120), nullable=False),
        sa.Column("scoring_version", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="ck_job_matches_overall_range",
        ),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_job_matches_user_id", "job_matches", ["user_id"], unique=False)
    op.create_index("ix_job_matches_resume_id", "job_matches", ["resume_id"], unique=False)
    op.create_index("ix_job_matches_job_id", "job_matches", ["job_id"], unique=False)
    op.create_index("ix_job_matches_created_at", "job_matches", ["created_at"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    op.drop_index("ix_job_matches_created_at", table_name="job_matches")
    op.drop_index("ix_job_matches_job_id", table_name="job_matches")
    op.drop_index("ix_job_matches_resume_id", table_name="job_matches")
    op.drop_index("ix_job_matches_user_id", table_name="job_matches")
    op.drop_table("job_matches")

    if is_pg:
        op.execute("DROP INDEX IF EXISTS ix_job_embeddings_hnsw")
    op.drop_index("ix_job_embeddings_content_hash", table_name="job_embeddings")
    op.drop_index("ix_job_embeddings_job_id", table_name="job_embeddings")
    op.drop_table("job_embeddings")

    op.drop_index("ix_resume_embeddings_content_hash", table_name="resume_embeddings")
    op.drop_index("ix_resume_embeddings_user_id", table_name="resume_embeddings")
    op.drop_index("ix_resume_embeddings_resume_id", table_name="resume_embeddings")
    op.drop_table("resume_embeddings")

    op.drop_index("ix_saved_jobs_job_id", table_name="saved_jobs")
    op.drop_index("ix_saved_jobs_user_id", table_name="saved_jobs")
    op.drop_table("saved_jobs")

    op.drop_index("ix_jobs_is_active", table_name="jobs")
    op.drop_index("ix_jobs_employment_type", table_name="jobs")
    op.drop_index("ix_jobs_location", table_name="jobs")
    op.drop_index("ix_jobs_company_name", table_name="jobs")
    op.drop_index("ix_jobs_title", table_name="jobs")
    op.drop_table("jobs")

    op.drop_column("users", "is_admin")
