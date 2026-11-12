"""Persist bounded plain-text uploads in their owning collection."""

import sqlalchemy as sa
from alembic import op

revision = "0004_text_sources"
down_revision = "0003_local_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("uuidv7()")),
        sa.Column("collection_id", sa.Uuid(), sa.ForeignKey("app.collections.id"), nullable=False),
        sa.Column("filename", sa.String(240), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="uploaded"),
        sa.CheckConstraint(
            "byte_size BETWEEN 1 AND 262144 AND octet_length(content) = byte_size",
            name="ck_sources_size",
        ),
        sa.UniqueConstraint("collection_id", "filename", "sha256", name="uq_sources_upload"),
        schema="app",
    )
    op.create_index("ix_sources_collection_id_id", "sources", ["collection_id", "id"], schema="app")


def downgrade() -> None:
    op.execute("LOCK TABLE app.sources IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT FROM app.sources) THEN
            RAISE EXCEPTION 'Refusing to drop a populated source table';
        END IF;
    END $$""")
    op.drop_table("sources", schema="app")
