"""Admit private questions atomically and return the original run on retries."""

from datetime import date, datetime, time, timedelta, timezone
from math import ceil
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select

from sourcethread.api.accounts import Owner, Session
from sourcethread.api.sources import require_collection
from sourcethread.db.models import Account, QuestionRun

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
        return value


class RunView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    collection_id: UUID
    question: str
    status: Literal["accepted"]
    created_at: datetime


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
        return Submission(run=RunView.model_validate(existing), allowance=allowance)
    if allowance.remaining == 0:
        raise HTTPException(
            429,
            detail={
                "message": "Daily question allowance reached.",
                "allowance": allowance.model_dump(mode="json"),
            },
            headers={"Retry-After": str(max(1, ceil((allowance.resets_at - now).total_seconds())))},
        )
    run = QuestionRun(
        owner_id=owner,
        collection_id=collection_id,
        idempotency_key=idempotency_key,
        question=payload.question,
        quota_day=day,
        created_at=now,
    )
    session.add(run)
    await session.flush()
    allowance.used += 1
    allowance.remaining -= 1
    # The shared Session dependency commits before returning the response, or rolls back everything.
    return Submission(run=RunView.model_validate(run), allowance=allowance)


@router.get("/collections/{collection_id}/questions/{run_id}")
async def get_question(
    collection_id: UUID, run_id: UUID, owner: Owner, session: Session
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
    return RunView.model_validate(run)
