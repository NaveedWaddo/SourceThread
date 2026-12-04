"""Read-only SSE snapshots and idempotent cancellation of owned questions."""

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from time import monotonic
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import text

from sourcethread.answers.journal import CLEAN_EXECUTION
from sourcethread.api.accounts import DB, Bearer, Owner, Session, account_id
from sourcethread.api.questions import RunView, get_question
from sourcethread.api.sources import require_collection

router = APIRouter(prefix="/api/v1", tags=["questions"])
ACTIVE = {"queued", "running"}


async def snapshots(
    load: Callable[[], Awaitable[RunView]],
    disconnected: Callable[[], Awaitable[bool]],
    *,
    duration: float = 30,
    interval: float = 1,
) -> AsyncIterator[str]:
    """Latest-state delivery, not an event log. Never hold a DB transaction while yielding."""
    deadline = monotonic() + duration
    previous = ""
    while monotonic() < deadline:
        if await disconnected():
            return
        try:
            run = await load()
        except HTTPException as error:
            status = error.status_code if error.status_code in {401, 404} else 503
            yield "event: unavailable\ndata: " + json.dumps({"status": status}) + "\n\n"
            return
        except Exception:
            yield 'event: unavailable\ndata: {"status":503}\n\n'
            return
        payload = run.model_dump_json()
        if payload != previous:
            yield "event: run\ndata: " + payload + "\n\n"
            previous = payload
        else:
            yield ": keepalive\n\n"
        if run.status not in ACTIVE:
            return
        await asyncio.sleep(interval)


@router.get("/collections/{collection_id}/questions/{run_id}/events")
async def question_events(
    collection_id: UUID,
    run_id: UUID,
    owner: Owner,
    session: Session,
    credentials: Bearer,
    db: DB,
    request: Request,
) -> StreamingResponse:
    # Return HTTP errors before opening a stream. Function-scoped Session then closes.
    await get_question(collection_id, run_id, owner, session, Response())

    async def load() -> RunView:
        async with db.sessions.begin() as current:
            # Each snapshot rechecks token expiry/revocation and collection/run ownership.
            current_owner = await account_id(credentials, current)
            return await get_question(collection_id, run_id, current_owner, current, Response())

    return StreamingResponse(
        snapshots(load, request.is_disconnected),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
    )


@router.post("/collections/{collection_id}/questions/{run_id}/cancel")
async def cancel_question(
    collection_id: UUID,
    run_id: UUID,
    owner: Owner,
    session: Session,
    response: Response,
) -> RunView:
    await require_collection(collection_id, owner, session)
    # Conditional UPDATE serializes cancellation against publication/claim. First terminal
    # writer wins; repeated cancellation returns the existing state and consumes no quota.
    await session.execute(
        text(f"""
        UPDATE app.question_runs SET status='cancelled', phase='cancelled',
            answer=NULL, failure=NULL, execution={CLEAN_EXECUTION},
            lease_id=NULL, lease_until=NULL, finished_at=clock_timestamp()
        WHERE id=:id AND collection_id=:collection AND owner_id=:owner
          AND status IN ('queued','running')
    """),
        {"id": run_id, "collection": collection_id, "owner": owner},
    )
    return await get_question(collection_id, run_id, owner, session, response)
