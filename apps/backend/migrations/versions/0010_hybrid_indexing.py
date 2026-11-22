"""Durable indexing leases and atomic retrieval snapshot publication."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0010_hybrid_indexing"
down_revision = "0009_question_admission"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "collection_indexes",
        sa.Column(
            "collection_id",
            sa.Uuid(),
            sa.ForeignKey("app.collections.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(24), nullable=False, server_default="queued"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("lease_id", sa.Uuid()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("active_generation", sa.Uuid()),
        sa.Column("indexed_revision", sa.Integer()),
        sa.Column("failure", sa.String(200)),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("clock_timestamp()"),
        ),
        sa.CheckConstraint("revision >= 1 AND attempts >= 0", name="ck_collection_indexes_counts"),
        sa.CheckConstraint(
            "(status='processing' AND lease_id IS NOT NULL AND lease_until IS NOT NULL) OR "
            "(status IN ('queued','ready','failed') AND lease_id IS NULL AND lease_until IS NULL)",
            name="ck_collection_indexes_state",
        ),
        sa.CheckConstraint(
            "status <> 'ready' OR (active_generation IS NOT NULL "
            "AND indexed_revision IS NOT NULL AND indexed_revision=revision)",
            name="ck_collection_indexes_ready",
        ),
        schema="app",
    )
    op.create_table(
        "index_generations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("collection_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("configuration_hash", sa.String(64), nullable=False),
        sa.Column("manifest_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="building"),
        sa.Column("passage_count", sa.Integer(), nullable=False),
        sa.Column("lexical", JSONB()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("clock_timestamp()"),
        ),
        sa.Column("last_cleanup_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "status IN ('building','ready','garbage')", name="ck_index_generation_state"
        ),
        sa.CheckConstraint("passage_count >= 0", name="ck_index_generation_count"),
        schema="app",
    )
    op.create_index(
        "ix_index_generations_collection", "index_generations", ["collection_id"], schema="app"
    )


def downgrade() -> None:
    # Stop indexing first. External Chroma collections need cleanup before this downgrade.
    op.drop_table("index_generations", schema="app")
    op.drop_table("collection_indexes", schema="app")
