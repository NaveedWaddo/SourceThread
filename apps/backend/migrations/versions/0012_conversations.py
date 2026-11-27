"""Group questions into private conversations without changing historical answers."""

import sqlalchemy as sa
from alembic import op

revision = "0012_conversations"
down_revision = "0011_answer_execution"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("uuidv7()")),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("app.accounts.id"), nullable=False),
        sa.Column("collection_id", sa.Uuid(), sa.ForeignKey("app.collections.id"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("id", "collection_id", "owner_id", name="uq_conversations_scope"),
        schema="app",
    )
    op.create_index(
        "ix_conversations_collection_id", "conversations", ["collection_id", "id"], schema="app"
    )
    op.add_column("question_runs", sa.Column("conversation_id", sa.Uuid()), schema="app")
    # Old standalone questions each become their own conversation, preserving IDs and quota.
    op.execute("""INSERT INTO app.conversations (id, owner_id, collection_id, title, created_at)
        SELECT id, owner_id, collection_id, left(question,120), created_at
        FROM app.question_runs""")
    op.execute("UPDATE app.question_runs SET conversation_id=id")
    op.alter_column("question_runs", "conversation_id", nullable=False, schema="app")
    op.create_foreign_key(
        "fk_question_runs_conversation_scope",
        "question_runs",
        "conversations",
        ["conversation_id", "collection_id", "owner_id"],
        ["id", "collection_id", "owner_id"],
        source_schema="app",
        referent_schema="app",
    )
    op.create_index(
        "ix_question_runs_conversation_id", "question_runs", ["conversation_id", "id"], schema="app"
    )
    op.create_index(
        "uq_question_runs_active_conversation",
        "question_runs",
        ["conversation_id"],
        unique=True,
        schema="app",
        postgresql_where=sa.text("status IN ('queued','running')"),
    )


def downgrade() -> None:
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM app.conversations)
        THEN RAISE EXCEPTION 'Conversations exist; preserve history before downgrade';
        END IF; END $$""")
    op.drop_index("uq_question_runs_active_conversation", "question_runs", schema="app")
    op.drop_index("ix_question_runs_conversation_id", "question_runs", schema="app")
    op.drop_constraint("fk_question_runs_conversation_scope", "question_runs", schema="app")
    op.drop_column("question_runs", "conversation_id", schema="app")
    op.drop_table("conversations", schema="app")
