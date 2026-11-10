"""Bounded asynchronous database access and readiness."""

import asyncio
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from sourcethread.core.config import Settings

READINESS_TIMEOUT_SECONDS = 5.0
CONNECT_ARGS = {"connect_timeout": 2, "options": "-c statement_timeout=2000 -c lock_timeout=1000"}


@dataclass(frozen=True)
class Readiness:
    database: Literal["ok", "unavailable"]
    schema: Literal["ok", "missing", "revision_mismatch"] | None = None

    @property
    def ready(self) -> bool:
        return self.database == "ok" and self.schema == "ok"

    def body(self) -> dict[str, object]:
        checks: dict[str, str] = {"database": self.database}
        if self.schema is not None:
            checks["schema"] = self.schema
        return {"status": "ready" if self.ready else "not_ready", "checks": checks}


def create_database_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        settings.database_url.get_secret_value(),
        connect_args=CONNECT_ARGS,
        pool_size=5,
        max_overflow=0,
        pool_timeout=1,
        pool_pre_ping=True,
        echo=False,
        hide_parameters=True,
    )


class Database:
    def __init__(self, engine: AsyncEngine, revision: str) -> None:
        self.engine = engine
        self.revision = revision
        self.sessions: async_sessionmaker[AsyncSession] = async_sessionmaker(
            engine, expire_on_commit=False
        )

    async def readiness(self) -> Readiness:
        try:
            async with asyncio.timeout(READINESS_TIMEOUT_SECONDS):
                async with self.engine.connect() as connection:
                    exists = (
                        await connection.execute(
                            text(
                                "SELECT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname='app'), "
                                "to_regclass('public.alembic_version') IS NOT NULL"
                            )
                        )
                    ).one()
                    if not all(exists):
                        return Readiness("ok", "missing")
                    revisions = set(
                        (
                            await connection.execute(
                                text("SELECT version_num FROM public.alembic_version")
                            )
                        )
                        .scalars()
                        .all()
                    )
                    return Readiness(
                        "ok", "ok" if revisions == {self.revision} else "revision_mismatch"
                    )
        except (TimeoutError, PoolTimeoutError, OperationalError, InterfaceError):
            return Readiness("unavailable")
        except DBAPIError as error:
            code = getattr(error.orig, "sqlstate", None)
            if code in {"42P01", "3F000"}:
                return Readiness("ok", "missing")
            if code == "42501" or error.connection_invalidated:
                return Readiness("unavailable")
            raise
