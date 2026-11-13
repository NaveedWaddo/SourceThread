"""Store source passages and requeue sources verified by the previous worker."""

import sqlalchemy as sa
from alembic import op

revision = "0006_source_passages"
down_revision = "0005_ingestion_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sources",
        sa.Column("passage_count", sa.Integer(), nullable=False, server_default="0"),
        schema="app",
    )
    op.create_table(
        "passages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "source_id",
            sa.Uuid(),
            sa.ForeignKey("app.sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("extractor", sa.String(32), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("start_byte", sa.Integer(), nullable=False),
        sa.Column("end_byte", sa.Integer(), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=False),
        sa.UniqueConstraint("source_id", "ordinal", name="uq_passages_source_ordinal"),
        sa.CheckConstraint(
            "ordinal >= 1 AND start_byte >= 0 AND end_byte > start_byte "
            "AND start_line >= 1 AND end_line >= start_line",
            name="ck_passages_location",
        ),
        schema="app",
    )
    op.execute("""UPDATE app.sources SET status='queued', attempts=0,
                  lease_id=NULL, lease_until=NULL
                  WHERE status IN ('ready','processing')""")
    op.create_check_constraint(
        "ck_sources_passage_count",
        "sources",
        "(status='ready' AND passage_count>0) OR (status<>'ready' AND passage_count=0)",
        schema="app",
    )


def downgrade() -> None:
    # Passages are derived. Original upload bytes and source identities remain available.
    op.drop_constraint("ck_sources_passage_count", "sources", schema="app", type_="check")
    op.drop_table("passages", schema="app")
    op.drop_column("sources", "passage_count", schema="app")
