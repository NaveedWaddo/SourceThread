"""Named private reports reuse the canonical answer and its invalidation lifecycle."""

import sqlalchemy as sa
from alembic import op

revision = "0014_saved_reports"
down_revision = "0013_question_cancellation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "saved_reports",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("uuidv7()")),
        sa.Column(
            "run_id",
            sa.Uuid(),
            sa.ForeignKey("app.question_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("clock_timestamp()"),
        ),
        sa.CheckConstraint("length(btrim(title)) > 0", name="ck_saved_reports_title"),
        schema="app",
    )


def downgrade() -> None:
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM app.saved_reports)
        THEN RAISE EXCEPTION 'Saved reports exist; preserve them before downgrade';
        END IF; END $$""")
    op.drop_table("saved_reports", schema="app")
