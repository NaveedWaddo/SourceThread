"""Add PDF locations, web snapshots and refresh state."""

import sqlalchemy as sa
from alembic import op

revision = "0008_source_imports"
down_revision = "0007_passage_search"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for column in (
        sa.Column("kind", sa.String(8), nullable=False, server_default="text"),
        sa.Column("url", sa.String(2048)),
        sa.Column("citation_url", sa.String(2048)),
        sa.Column("indexed_at", sa.DateTime(timezone=True)),
        sa.Column("failure", sa.String(200)),
    ):
        op.add_column("sources", column, schema="app")
    op.add_column("passages", sa.Column("page_number", sa.Integer()), schema="app")
    op.drop_constraint("uq_sources_upload", "sources", schema="app")
    op.create_index(
        "uq_sources_upload",
        "sources",
        ["collection_id", "filename", "sha256"],
        schema="app",
        unique=True,
        postgresql_where=sa.text("url IS NULL"),
    )
    op.create_unique_constraint("uq_sources_url", "sources", ["collection_id", "url"], schema="app")
    op.drop_constraint("ck_sources_size", "sources", schema="app")
    op.create_check_constraint(
        "ck_sources_size",
        "sources",
        "octet_length(content)=byte_size AND ((kind='text' AND url IS NULL AND byte_size "
        "BETWEEN 1 AND 262144) OR (kind='pdf' AND url IS NULL AND byte_size BETWEEN 1 AND "
        "4194304) OR (kind='web' AND url IS NOT NULL AND byte_size BETWEEN 0 AND 1048576))",
        schema="app",
    )
    op.drop_constraint("ck_sources_passage_count", "sources", schema="app")
    op.create_check_constraint(
        "ck_sources_passage_count",
        "sources",
        "passage_count >= 0 AND (status <> 'ready' OR passage_count > 0) AND "
        "(kind='web' OR status='ready' OR passage_count=0)",
        schema="app",
    )


def downgrade() -> None:
    # The preceding schema cannot represent these records. Preserve them on rollback.
    if op.get_bind().scalar(sa.text("SELECT EXISTS(SELECT 1 FROM app.sources WHERE kind<>'text')")):
        raise RuntimeError("Remove PDF and web sources before downgrading Stage 3 imports.")
    op.drop_constraint("ck_sources_passage_count", "sources", schema="app")
    op.create_check_constraint(
        "ck_sources_passage_count",
        "sources",
        "(status='ready' AND passage_count>0) OR (status<>'ready' AND passage_count=0)",
        schema="app",
    )
    op.drop_constraint("ck_sources_size", "sources", schema="app")
    op.create_check_constraint(
        "ck_sources_size",
        "sources",
        "byte_size BETWEEN 1 AND 262144 AND octet_length(content) = byte_size",
        schema="app",
    )
    op.drop_index("uq_sources_upload", table_name="sources", schema="app")
    op.drop_constraint("uq_sources_url", "sources", schema="app")
    op.create_unique_constraint(
        "uq_sources_upload", "sources", ["collection_id", "filename", "sha256"], schema="app"
    )
    op.drop_column("passages", "page_number", schema="app")
    for name in ("failure", "indexed_at", "citation_url", "url", "kind"):
        op.drop_column("sources", name, schema="app")
