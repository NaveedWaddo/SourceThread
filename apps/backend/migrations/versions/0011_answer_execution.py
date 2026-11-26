"""Durable question execution; historical accepted runs stay unscheduled."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0011_answer_execution"
down_revision = "0010_hybrid_indexing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_question_runs_status", "question_runs", schema="app")
    op.create_check_constraint(
        "ck_question_runs_status",
        "question_runs",
        "status IN ('accepted','queued','running','completed','failed')",
        schema="app",
    )
    for column in (
        sa.Column("phase", sa.String(24), nullable=False, server_default="queued"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("lease_id", sa.Uuid()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("failure", sa.String(200)),
        sa.Column("execution", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("answer", JSONB()),
    ):
        op.add_column("question_runs", column, schema="app")
    op.create_check_constraint(
        "ck_question_runs_lease",
        "question_runs",
        "attempts >= 0 AND ((status='running' AND lease_id IS NOT NULL "
        "AND lease_until IS NOT NULL) "
        "OR (status<>'running' AND lease_id IS NULL AND lease_until IS NULL))",
        schema="app",
    )
    op.create_index(
        "ix_question_runs_pending",
        "question_runs",
        ["created_at", "id"],
        schema="app",
        postgresql_where=sa.text("status IN ('queued','running')"),
    )


def downgrade() -> None:
    # Refuse a destructive downgrade once execution data exists.
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM app.question_runs WHERE status<>'accepted')
        THEN RAISE EXCEPTION 'Execution records exist; preserve them before downgrade';
        END IF; END $$""")
    op.drop_constraint("ck_question_runs_lease", "question_runs", schema="app")
    op.drop_index("ix_question_runs_pending", "question_runs", schema="app")
    op.drop_constraint("ck_question_runs_status", "question_runs", schema="app")
    for name in (
        "answer",
        "execution",
        "failure",
        "finished_at",
        "lease_until",
        "lease_id",
        "attempts",
        "phase",
    ):
        op.drop_column("question_runs", name, schema="app")
    op.create_check_constraint(
        "ck_question_runs_status", "question_runs", "status='accepted'", schema="app"
    )
