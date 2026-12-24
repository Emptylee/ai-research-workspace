"""add local document to chat threads

Revision ID: f1a2b3c4d5e6
Revises: d2e4b7a9c1f3
Create Date: 2026-12-22
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "f1a2b3c4d5e6"
down_revision = "8216c6ba14ab"
depends_on = None


def upgrade() -> None:
    op.add_column(
        "chat_threads",
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_chat_threads_document_id",
        "chat_threads",
        "source_documents",
        ["document_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_chat_threads_document_id",
        "chat_threads",
        ["document_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_chat_threads_document_id", table_name="chat_threads")
    op.drop_constraint(
        "fk_chat_threads_document_id",
        "chat_threads",
        type_="foreignkey",
    )
    op.drop_column("chat_threads", "document_id")
