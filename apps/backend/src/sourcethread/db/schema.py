"""Application-owned metadata and local migration graph."""

from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.util.exc import CommandError
from sqlalchemy import MetaData

from sourcethread.core.config import BACKEND_ROOT, ConfigurationError

metadata = MetaData(schema="app")


def migration_config() -> Config:
    return Config(str(BACKEND_ROOT / "alembic.ini"))


def expected_revision() -> str:
    try:
        heads = ScriptDirectory.from_config(migration_config()).get_heads()
    except (CommandError, OSError):
        raise ConfigurationError("Cannot load application migrations. Check alembic.ini.") from None
    if len(heads) != 1:
        raise ConfigurationError("Application migrations must have exactly one head.")
    return heads[0]
