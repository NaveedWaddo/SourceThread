"""Create the application namespace without inventing future feature tables."""

from alembic import op
from sqlalchemy.schema import CreateSchema, DropSchema

revision = "0001_application_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(CreateSchema("app"))


def downgrade() -> None:
    # Refuse to remove a schema that contains objects; never cascade-delete data.
    op.execute(DropSchema("app", cascade=False))
