"""Add document metadata columns, chunk offsets, and knowledge_search_history table.

Revision ID: 0006_rag_enhancements
Revises: 0005_rag_documents_and_chunks
Create Date: 2026-12-28 01:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_rag_enhancements"
down_revision: str | Sequence[str] | None = "0005_rag_documents_and_chunks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    jsonb_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    # Non-destructive additions to existing documents table
    op.add_column("documents", sa.Column("file_type", sa.String(length=16), nullable=True))
    op.add_column("documents", sa.Column("file_size", sa.Integer(), nullable=True))
    op.add_column("documents", sa.Column("total_pages", sa.Integer(), nullable=True))

    # Non-destructive character offset additions to document_chunks
    op.add_column("document_chunks", sa.Column("start_position", sa.Integer(), nullable=True))
    op.add_column("document_chunks", sa.Column("end_position", sa.Integer(), nullable=True))

    # User-scoped knowledge search query history (never stores document content)
    op.create_table(
        "knowledge_search_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("query", sa.String(length=1000), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False, server_default=sa.text("'hybrid'")),
        sa.Column("result_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("filters", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_knowledge_search_history_user_id",
        "knowledge_search_history",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_knowledge_search_history_created_at",
        "knowledge_search_history",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_knowledge_search_history_created_at", table_name="knowledge_search_history")
    op.drop_index("ix_knowledge_search_history_user_id", table_name="knowledge_search_history")
    op.drop_table("knowledge_search_history")

    op.drop_column("document_chunks", "end_position")
    op.drop_column("document_chunks", "start_position")

    op.drop_column("documents", "total_pages")
    op.drop_column("documents", "file_size")
    op.drop_column("documents", "file_type")
