"""Queue existing and new uploads for background processing."""

import sqlalchemy as sa
from alembic import op

revision = "0005_ingestion_jobs"
down_revision = "0004_text_sources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sources",
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        schema="app",
    )
    op.add_column("sources", sa.Column("lease_id", sa.Uuid()), schema="app")
    op.add_column("sources", sa.Column("lease_until", sa.DateTime(timezone=True)), schema="app")
    op.execute("UPDATE app.sources SET status='queued' WHERE status='uploaded'")
    op.alter_column("sources", "status", server_default="queued", schema="app")
    op.create_check_constraint(
        "ck_sources_job_state",
        "sources",
        "attempts >= 0 AND ((status = 'processing' "
        "AND lease_id IS NOT NULL AND lease_until IS NOT NULL) "
        "OR (status IN ('queued','ready','failed') "
        "AND lease_id IS NULL AND lease_until IS NULL))",
        schema="app",
    )
    op.create_index(
        "ix_sources_pending",
        "sources",
        ["id"],
        schema="app",
        postgresql_where=sa.text("status IN ('queued','processing')"),
    )


def downgrade() -> None:
    op.drop_index("ix_sources_pending", table_name="sources", schema="app")
    op.drop_constraint("ck_sources_job_state", "sources", schema="app", type_="check")
    op.alter_column("sources", "status", server_default="uploaded", schema="app")
    op.execute("UPDATE app.sources SET status='uploaded'")
    for column in ("lease_until", "lease_id", "attempts"):
        op.drop_column("sources", column, schema="app")
