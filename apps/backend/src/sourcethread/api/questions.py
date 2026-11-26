"""Admit private questions atomically and return the original run on retries."""

from datetime import date, datetime, time, timedelta, timezone
from math import ceil
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select

from sourcethread.ai.catalog import load_catalog
from sourcethread.answers.contracts import Answer, Citation
from sourcethread.answers.evidence import resolve
from sourcethread.answers.jobs import Execution
from sourcethread.api.accounts import Owner, Session
from sourcethread.api.sources import require_collection
from sourcethread.db.models import Account, QuestionRun
from sourcethread.retrieval.contracts import RetrievalError

router = APIRouter(prefix="/api/v1", tags=["questions"])
# India uses UTC+05:30 year-round. An explicit offset also works on Windows without tzdata.
INDIA_TIME = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")


class QuestionInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=4000)

    @field_validator("question")
    @classmethod
    def valid_text(cls, value: str) -> str:
        if any(ord(char) < 32 and char not in "\n\r\t" or ord(char) == 127 for char in value):
            raise ValueError("Question contains unsupported control characters.")
        if len(value.encode()) > 8000 or not any(char.isalnum() for char in value):
            raise ValueError(
                "Question must contain letters or numbers and fit within 8000 UTF-8 bytes."
            )
        return value


class RunView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    collection_id: UUID
    question: str
    status: Literal["accepted", "queued", "running", "completed", "failed"]
    created_at: datetime
    phase: str
    failure: str | None = None
    answer: Answer | None = None
    citations: list[Citation] = Field(default_factory=list)
    model: str | None = None
    usage: dict[str, object] = Field(default_factory=dict)


async def view(run: QuestionRun, owner: UUID, session: Session) -> RunView:
    result = RunView.model_validate(run)
    if run.execution:
        execution = Execution.model_validate(run.execution)
        result.model = execution.model.name
        result.usage = execution.usage
        if result.answer:
            try:
                result.citations = await resolve(
                    session, owner, run.collection_id, execution.references
                )
            except RetrievalError:
                result.answer = None
                result.status = "failed"
                result.phase = "failed"
                result.failure = (
                    "A source used by this answer is no longer available. Submit a new question."
                )
    return result


class Allowance(BaseModel):
    limit: int
    used: int
    remaining: int
    resets_at: datetime
    timezone: Literal["Asia/Kolkata"] = "Asia/Kolkata"


class Submission(BaseModel):
    run: RunView
    allowance: Allowance


def allowance_day(now: datetime) -> tuple[date, datetime]:
    day = now.astimezone(INDIA_TIME).date()
    return day, datetime.combine(day + timedelta(days=1), time.min, INDIA_TIME)


async def current_allowance(
    owner: UUID, session: Session, limit: int
) -> tuple[date, datetime, Allowance]:
    # Read the database clock after acquiring the admission lock, including across midnight.
    now = (await session.execute(select(func.clock_timestamp()))).scalar_one()
    day, resets_at = allowance_day(now)
    used = (
        await session.execute(
            select(func.count())
            .select_from(QuestionRun)
            .where(
                QuestionRun.owner_id == owner,
                QuestionRun.quota_day == day,
            )
        )
    ).scalar_one()
    return (
        day,
        now,
        Allowance(limit=limit, used=used, remaining=max(0, limit - used), resets_at=resets_at),
    )


@router.get("/me/question-allowance")
async def get_allowance(owner: Owner, session: Session, request: Request) -> Allowance:
    _, _, allowance = await current_allowance(
        owner, session, request.app.state.settings.daily_question_limit
    )
    return allowance


@router.post("/collections/{collection_id}/questions", status_code=201)
async def submit_question(
    collection_id: UUID,
    payload: QuestionInput,
    owner: Owner,
    session: Session,
    request: Request,
    response: Response,
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> Submission:
    await require_collection(collection_id, owner, session)
    # Serialize admissions for one account. Other accounts proceed independently.
    await session.execute(select(Account.id).where(Account.id == owner).with_for_update())
    existing = await session.scalar(
        select(QuestionRun).where(
            QuestionRun.owner_id == owner,
            QuestionRun.idempotency_key == idempotency_key,
        )
    )
    if existing is not None and (
        existing.collection_id != collection_id or existing.question != payload.question
    ):
        raise HTTPException(
            409, "This request key was already used for a different question or collection."
        )
    day, now, allowance = await current_allowance(
        owner, session, request.app.state.settings.daily_question_limit
    )
    if existing is not None:
        response.status_code = 200
        return Submission(run=await view(existing, owner, session), allowance=allowance)
    if allowance.remaining == 0:
        raise HTTPException(
            429,
            detail={
                "message": "Daily question allowance reached.",
                "allowance": allowance.model_dump(mode="json"),
            },
            headers={"Retry-After": str(max(1, ceil((allowance.resets_at - now).total_seconds())))},
        )
    catalog = load_catalog()
    run = QuestionRun(
        owner_id=owner,
        collection_id=collection_id,
        idempotency_key=idempotency_key,
        question=payload.question,
        quota_day=day,
        created_at=now,
        status="queued",
        execution=Execution(
            model=catalog.select(catalog.default_generation, "generation")
        ).model_dump(mode="json"),
    )
    session.add(run)
    await session.flush()
    allowance.used += 1
    allowance.remaining -= 1
    # The shared Session dependency commits before returning the response, or rolls back everything.
    return Submission(run=await view(run, owner, session), allowance=allowance)


@router.get("/collections/{collection_id}/questions/{run_id}")
async def get_question(
    collection_id: UUID, run_id: UUID, owner: Owner, session: Session, response: Response
) -> RunView:
    await require_collection(collection_id, owner, session)
    run = await session.scalar(
        select(QuestionRun).where(
            QuestionRun.id == run_id,
            QuestionRun.owner_id == owner,
            QuestionRun.collection_id == collection_id,
        )
    )
    if run is None:
        raise HTTPException(404, "Question not found.")
    response.headers["Cache-Control"] = "no-store"
    return await view(run, owner, session)
