"""Explicit synchronous migrations, isolated from the API process."""

from alembic import context
from alembic.runtime.environment import NameFilterParentNames, NameFilterType
from alembic.util.exc import CommandError
from sqlalchemy import create_engine, pool
from sqlalchemy.exc import SQLAlchemyError

from sourcethread.core.config import load_settings
from sourcethread.db.runtime import CONNECT_ARGS
from sourcethread.db.schema import metadata


def include_name(
    name: str | None,
    type_: NameFilterType,
    parent_names: NameFilterParentNames,
) -> bool:
    if type_ == "schema":
        return name == "app"
    if type_ == "table":
        return parent_names.get("schema_qualified_table_name") in metadata.tables
    return True


def run_migrations() -> None:
    settings = load_settings()
    if context.is_offline_mode():
        context.configure(
            url=settings.database_url.get_secret_value(),
            target_metadata=metadata,
            literal_binds=True,
            version_table_schema="public",
        )
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = create_engine(
        settings.database_url.get_secret_value(),
        poolclass=pool.NullPool,
        connect_args=CONNECT_ARGS,
        echo=False,
        hide_parameters=True,
    )
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=metadata,
                include_schemas=True,
                include_name=include_name,
                version_table_schema="public",
            )
            with context.begin_transaction():
                context.run_migrations()
    except SQLAlchemyError:
        raise CommandError(
            "Database migration failed. Check connectivity, permissions, and schema state."
        ) from None
    finally:
        engine.dispose()


run_migrations()
