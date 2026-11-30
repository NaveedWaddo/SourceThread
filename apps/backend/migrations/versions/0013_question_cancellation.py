"""Allow a durable, terminal cancellation without losing question history or quota."""

from alembic import op

revision = "0013_question_cancellation"
down_revision = "0012_conversations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_question_runs_status", "question_runs", schema="app")
    op.create_check_constraint(
        "ck_question_runs_status",
        "question_runs",
        "status IN ('accepted','queued','running','completed','failed','cancelled')",
        schema="app",
    )


def downgrade() -> None:
    op.execute("""DO $$ BEGIN IF EXISTS (
        SELECT 1 FROM app.question_runs WHERE status='cancelled')
        THEN RAISE EXCEPTION 'Cancelled questions exist; preserve history before downgrade';
        END IF; END $$""")
    op.drop_constraint("ck_question_runs_status", "question_runs", schema="app")
    op.create_check_constraint(
        "ck_question_runs_status",
        "question_runs",
        "status IN ('accepted','queued','running','completed','failed')",
        schema="app",
    )
