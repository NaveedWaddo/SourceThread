"""Index existing and future passages for collection search."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import TSVECTOR

revision = "0007_passage_search"
down_revision = "0006_source_passages"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "passages",
        sa.Column(
            "search_vector",
            TSVECTOR(),
            sa.Computed("to_tsvector('simple'::regconfig, body)", persisted=True),
            nullable=False,
        ),
        schema="app",
    )
    op.create_index(
        "ix_passages_search_vector",
        "passages",
        ["search_vector"],
        schema="app",
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_passages_search_vector", table_name="passages", schema="app")
    op.drop_column("passages", "search_vector", schema="app")
