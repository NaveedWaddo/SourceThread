"""Store only explicitly entered account notes. Existing accounts start opted out."""

import sqlalchemy as sa
from alembic import op

revision = "0015_controlled_memory"
down_revision = "0014_saved_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "accounts",
        sa.Column("memory_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="app",
    )
    op.add_column("accounts", sa.Column("memory_revision", sa.Uuid()), schema="app")
    op.create_table(
        "memory_notes",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("uuidv7()")),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("app.accounts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("body", sa.String(240), nullable=False),
        sa.CheckConstraint("kind IN ('preference','background')", name="ck_memory_notes_kind"),
        sa.CheckConstraint("length(btrim(body)) > 0", name="ck_memory_notes_body"),
        schema="app",
    )
    op.create_index("ix_memory_notes_owner_id", "memory_notes", ["owner_id", "id"], schema="app")


def downgrade() -> None:
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM app.memory_notes)
        OR EXISTS (SELECT 1 FROM app.accounts WHERE memory_enabled)
        THEN RAISE EXCEPTION 'Remove memory notes and disable memory before downgrade';
        END IF; END $$""")
    op.drop_table("memory_notes", schema="app")
    op.drop_column("accounts", "memory_revision", schema="app")
    op.drop_column("accounts", "memory_enabled", schema="app")
