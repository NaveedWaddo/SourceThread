"""Create accounts and private collections."""

import sqlalchemy as sa
from alembic import op

revision = "0002_accounts_collections"
down_revision = "0001_application_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.UniqueConstraint("issuer", "subject", name="uq_accounts_identity"),
        schema="app",
    )
    op.create_table(
        "collections",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("uuidv7()")),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("app.accounts.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_collections_name"),
        schema="app",
    )
    op.create_index("ix_collections_owner_id_id", "collections", ["owner_id", "id"], schema="app")


def downgrade() -> None:
    op.execute("LOCK TABLE app.accounts, app.collections IN ACCESS EXCLUSIVE MODE")
    op.execute(
        """DO $$ BEGIN
        IF EXISTS (SELECT FROM app.accounts) OR EXISTS (SELECT FROM app.collections) THEN
            RAISE EXCEPTION 'Refusing to drop populated account or collection tables';
        END IF;
        END $$"""
    )
    op.drop_table("collections", schema="app")
    op.drop_table("accounts", schema="app")
