"""LangGraph-owned schema, explicitly initialized separately from application migrations."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url


@asynccontextmanager
async def checkpoints(
    database_url: str, *, setup: bool = False
) -> AsyncIterator[AsyncPostgresSaver]:
    url = make_url(database_url).set(drivername="postgresql")
    async with await AsyncConnection.connect(
        url.render_as_string(hide_password=False),
        autocommit=True,
        prepare_threshold=0,
        row_factory=dict_row,
        connect_timeout=3,
        options="-c search_path=graph -c statement_timeout=10000",
    ) as connection:
        if setup:
            await connection.execute("CREATE SCHEMA IF NOT EXISTS graph")
        saver = AsyncPostgresSaver(connection)
        if setup:
            await saver.setup()
        yield saver
