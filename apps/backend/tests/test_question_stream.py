"""Snapshot framing, disconnects and safe stream errors without services."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi import HTTPException

from sourcethread.api.live_questions import snapshots
from sourcethread.api.questions import RunView


def run_view(status: str = "running") -> RunView:
    return RunView(
        id=uuid4(),
        collection_id=uuid4(),
        conversation_id=uuid4(),
        question="Synthetic question",
        status=status,
        phase=status,
        created_at=datetime.now(UTC),
    )


def test_snapshots_send_changes_heartbeat_and_terminal() -> None:
    async def check() -> None:
        active = run_view()
        cancelled = active.model_copy(update={"status": "cancelled", "phase": "cancelled"})
        load = AsyncMock(side_effect=[active, active, cancelled])
        frames = [
            frame async for frame in snapshots(load, AsyncMock(return_value=False), interval=0)
        ]
        assert len(frames) == 3
        assert frames[0].startswith("event: run\ndata: ")
        assert frames[1] == ": keepalive\n\n"
        assert '"status":"cancelled"' in frames[2]
        assert load.await_count == 3

    asyncio.run(check())


def test_expired_session_and_deleted_collection_end_stream_without_private_error() -> None:
    async def check() -> None:
        for code in [401, 404, 500]:
            load = AsyncMock(side_effect=[run_view(), HTTPException(code, "private detail")])
            frames = [
                frame async for frame in snapshots(load, AsyncMock(return_value=False), interval=0)
            ]
            assert len(frames) == 2
            assert "event: unavailable" in frames[-1]
            assert str(code if code != 500 else 503) in frames[-1]
            assert "private detail" not in "".join(frames)

    asyncio.run(check())


def test_disconnect_releases_stream_without_loading_or_cancelling_work() -> None:
    async def check() -> None:
        load = AsyncMock()
        assert not [frame async for frame in snapshots(load, AsyncMock(return_value=True))]
        load.assert_not_awaited()

    asyncio.run(check())


def test_reconnection_reads_current_state_and_terminal_does_not_loop() -> None:
    async def check() -> None:
        load = AsyncMock(return_value=run_view("cancelled"))
        frames = [frame async for frame in snapshots(load, AsyncMock(return_value=False))]
        assert len(frames) == 1 and '"status":"cancelled"' in frames[0]
        load.assert_awaited_once()

    asyncio.run(check())
