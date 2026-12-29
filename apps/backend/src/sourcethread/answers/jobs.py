"""Question leases and a durable journal around billable external operations."""

import asyncio
from collections.abc import Awaitable
from dataclasses import dataclass
from uuid import UUID, uuid4

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from sourcethread.ai.catalog import ModelEntry
from sourcethread.ai.contracts import GenerationResult
from sourcethread.answers.contracts import WORKFLOW, Reference
from sourcethread.answers.failures import AnswerFailure, failure_message
from sourcethread.answers.investigation import MAX_SEARCHES, Step
from sourcethread.answers.journal import CLEAN_EXECUTION


class Execution(BaseModel):
    workflow: str = WORKFLOW
    model: ModelEntry
    context_run_ids: list[UUID] = Field(default_factory=list, max_length=3)
    # Keep only a consent/version marker in the journal. Never snapshot note bodies.
    memory_revision: UUID | None = None
    memory_used: bool = False
    retrieved: bool = False
    generation_id: UUID | None = None
    revision: int | None = None
    configuration_hash: str | None = None
    references: list[Reference] = Field(default_factory=list)
    generation_started: bool = False
    result: GenerationResult | None = None
    usage: dict[str, object] = Field(default_factory=dict)
    investigation_steps: list[Step] = Field(default_factory=list, max_length=MAX_SEARCHES)
    investigation_stop: str | None = None

    @property
    def uncertain(self) -> bool:
        return (self.generation_started and self.result is None) or any(
            step.started and step.result is None and step.decision is None
            for step in self.investigation_steps
        )


@dataclass
class Job:
    id: UUID
    owner_id: UUID
    collection_id: UUID
    question: str
    lease: UUID
    execution: Execution


class LostLease(RuntimeError):
    pass


async def ensure_owned(engine: AsyncEngine, job: Job) -> None:
    async with engine.connect() as db:
        exists = await db.scalar(
            text("""
            SELECT 1 FROM app.question_runs WHERE id=:id AND status='running'
              AND lease_id=:lease AND lease_until>clock_timestamp()
        """),
            {"id": job.id, "lease": job.lease},
        )
    if exists is None:
        raise LostLease()


async def while_owned(engine: AsyncEngine, job: Job, work: Awaitable[None]) -> None:
    async def monitor() -> None:
        while True:
            await asyncio.sleep(1)
            await ensure_owned(engine, job)

    task, guard = asyncio.ensure_future(work), asyncio.create_task(monitor())
    try:
        done, _ = await asyncio.wait((task, guard), return_when=asyncio.FIRST_COMPLETED)
        # Prefer a completed workflow if it raced with its own terminal lease clearance.
        await (task if task in done else guard)
    finally:
        task.cancel()
        guard.cancel()
        await asyncio.gather(task, guard, return_exceptions=True)


async def claim(engine: AsyncEngine) -> Job | None:
    async with engine.begin() as db:
        # Never schedule historical 'accepted' records implicitly.
        row = (
            await db.execute(
                text("""
            SELECT * FROM app.question_runs WHERE status='queued'
              OR (status='running' AND lease_until<=clock_timestamp())
            ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
        """)
            )
        ).one_or_none()
        if row is None:
            return None
        execution = Execution.model_validate(row.execution)
        uncertain = execution.uncertain
        if row.attempts >= 3 or uncertain:
            reason = (
                failure_message(AnswerFailure("unknown"))
                if uncertain
                else "Worker recovery limit reached. Submit a new question."
            )
            await db.execute(
                text(f"""
                UPDATE app.question_runs SET status='failed', phase='failed', failure=:reason,
                    execution={CLEAN_EXECUTION},
                    lease_id=NULL, lease_until=NULL, finished_at=clock_timestamp() WHERE id=:id
            """),
                {"id": row.id, "reason": reason},
            )
            return None
        lease = uuid4()
        await db.execute(
            text("""
            UPDATE app.question_runs SET status='running', phase='retrieving',
                attempts=attempts+1, lease_id=:lease,
                lease_until=clock_timestamp()+interval '5 minutes' WHERE id=:id
        """),
            {"id": row.id, "lease": lease},
        )
        return Job(row.id, row.owner_id, row.collection_id, row.question, lease, execution)


async def save(engine: AsyncEngine, job: Job, phase: str) -> None:
    async with engine.begin() as db:
        row = (
            await db.execute(
                text("""
            UPDATE app.question_runs SET execution=CAST(:execution AS jsonb), phase=:phase,
                lease_until=clock_timestamp()+interval '5 minutes'
            WHERE id=:id AND status='running' AND lease_id=:lease
              AND lease_until>clock_timestamp() RETURNING id
        """),
                {
                    "id": job.id,
                    "lease": job.lease,
                    "execution": job.execution.model_dump_json(),
                    "phase": phase,
                },
            )
        ).one_or_none()
        if row is None:
            raise LostLease()


async def fail(engine: AsyncEngine, job: Job, message: str) -> None:
    async with engine.begin() as db:
        await db.execute(
            text(f"""
            UPDATE app.question_runs SET status='failed', phase='failed', failure=:message,
                lease_id=NULL, lease_until=NULL, finished_at=clock_timestamp(),
                execution={CLEAN_EXECUTION}
            WHERE id=:id AND status='running' AND lease_id=:lease
              AND lease_until>clock_timestamp()
        """),
            {"id": job.id, "lease": job.lease, "message": message},
        )
