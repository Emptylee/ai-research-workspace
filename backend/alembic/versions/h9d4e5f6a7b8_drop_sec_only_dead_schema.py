"""drop sec-only dead schema

Revision ID: h9d4e5f6a7b8
Revises: g2b3c4d5e6f7
Create Date: 2026-12-24
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "h9d4e5f6a7b8"
down_revision = "g2b3c4d5e6f7"
depends_on = None


def upgrade() -> None:
    # document_tables was never written or read by the app; report_date was never populated.
    op.drop_table("document_tables")
    op.drop_column("source_documents", "report_date")


def downgrade() -> None:
    op.add_column("source_documents", sa.Column("report_date", sa.Date(), nullable=True))
    op.create_table(
        "document_tables",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("table_index", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("units", sa.String(length=255), nullable=True),
        sa.Column("markdown", sa.Text(), nullable=False),
        sa.Column(
            "table_data",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("source_html_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["source_documents.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "document_id",
            "table_index",
            name="uq_document_tables_document_table",
        ),
    )
    op.create_index(
        "ix_document_tables_document_id",
        "document_tables",
        ["document_id"],
        unique=False,
    )
