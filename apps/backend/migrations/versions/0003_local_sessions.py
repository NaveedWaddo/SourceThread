"""Add local credentials and revocable sessions without reassigning existing accounts."""

import sqlalchemy as sa
from alembic import op

revision = "0003_local_sessions"
down_revision = "0002_accounts_collections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("accounts", "issuer", schema="app", nullable=True)
    op.alter_column("accounts", "subject", schema="app", nullable=True)
    op.create_table(
        "credentials",
        sa.Column("username", sa.String(64), primary_key=True),
        sa.Column(
            "account_id", sa.Uuid(), sa.ForeignKey("app.accounts.id"), unique=True, nullable=False
        ),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column("recovery_digest", sa.LargeBinary(), nullable=False),
        schema="app",
    )
    op.create_table(
        "login_sessions",
        sa.Column("token_digest", sa.LargeBinary(), primary_key=True),
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("app.accounts.id"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        schema="app",
    )
    op.create_table(
        "auth_windows",
        sa.Column("key", sa.LargeBinary(), primary_key=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        schema="app",
    )
    for table, column in [
        ("login_sessions", "account_id"),
        ("login_sessions", "expires_at"),
        ("auth_windows", "expires_at"),
    ]:
        op.create_index(op.f(f"ix_app_{table}_{column}"), table, [column], schema="app")


def downgrade() -> None:
    # Restoring the old NOT NULL constraints fails transactionally if local accounts exist.
    op.alter_column("accounts", "issuer", schema="app", nullable=False)
    op.alter_column("accounts", "subject", schema="app", nullable=False)
    op.drop_table("auth_windows", schema="app")
    op.drop_table("login_sessions", schema="app")
    op.drop_table("credentials", schema="app")
