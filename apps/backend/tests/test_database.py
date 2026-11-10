import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from sourcethread.core.config import ConfigurationError, Settings
from sourcethread.db import runtime, schema
from sourcethread.db.runtime import Database, Readiness, create_database_engine


def test_readiness_timeout_cleans_up_and_can_recover(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = MagicMock()
    connection = AsyncMock()
    context = engine.connect.return_value
    context.__aenter__ = AsyncMock(return_value=connection)
    context.__aexit__ = AsyncMock(return_value=False)

    async def slow_query(*args: object) -> None:
        await asyncio.sleep(10)

    connection.execute.side_effect = slow_query
    monkeypatch.setattr(runtime, "READINESS_TIMEOUT_SECONDS", 0.01)
    database = Database(engine, "expected")
    assert asyncio.run(database.readiness()) == Readiness("unavailable")
    context.__aexit__.assert_awaited_once()
    connection.execute.side_effect = None
    query_result = MagicMock()
    query_result.one.return_value = (False, False)
    connection.execute.return_value = query_result
    assert asyncio.run(database.readiness()) == Readiness("ok", "missing")


def test_engine_creation_does_not_connect_and_sessions_are_independent() -> None:
    engine = create_database_engine(Settings(_env_file=None))
    database = Database(engine, "expected")
    assert database.sessions() is not database.sessions()
    assert engine.pool.checkedout() == 0
    asyncio.run(engine.dispose())


def test_multiple_migration_heads_fail_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    directory = MagicMock()
    directory.get_heads.return_value = ["one", "two"]
    monkeypatch.setattr(schema.ScriptDirectory, "from_config", lambda _: directory)
    with pytest.raises(ConfigurationError, match="exactly one head"):
        schema.expected_revision()
