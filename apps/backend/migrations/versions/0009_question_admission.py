"""Persist accepted questions and enforce a unique request per account."""

import sqlalchemy as sa
from alembic import op

revision = "0009_question_admission"
down_revision = "0008_source_imports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "question_runs",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("uuidv7()")),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("app.accounts.id"), nullable=False),
        sa.Column("collection_id", sa.Uuid(), sa.ForeignKey("app.collections.id"), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("quota_day", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="accepted"),
        sa.UniqueConstraint("owner_id", "idempotency_key", name="uq_question_runs_request"),
        sa.CheckConstraint(
            "length(btrim(question)) BETWEEN 1 AND 4000", name="ck_question_runs_text"
        ),
        sa.CheckConstraint("status = 'accepted'", name="ck_question_runs_status"),
        schema="app",
    )
    op.create_index(
        "ix_question_runs_owner_day", "question_runs", ["owner_id", "quota_day"], schema="app"
    )


def downgrade() -> None:
    op.drop_table("question_runs", schema="app")
