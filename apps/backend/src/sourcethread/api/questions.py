"""Admit private questions atomically and return the original run on retries."""

from datetime import date, datetime, time, timedelta, timezone
from math import ceil
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select

from sourcethread.ai.contracts import Provider
from sourcethread.answers.contracts import WORKFLOW, Answer, Citation
from sourcethread.answers.evidence import resolve
from sourcethread.answers.investigation import WORKFLOW as INVESTIGATION_WORKFLOW
from sourcethread.answers.jobs import Execution
from sourcethread.api.accounts import Owner, Session
from sourcethread.api.models import configured_models
from sourcethread.api.sources import require_collection
from sourcethread.db.models import Account, Conversation, QuestionRun
from sourcethread.retrieval.contracts import RetrievalError

router = APIRouter(prefix="/api/v1", tags=["questions"])
# India uses UTC+05:30 year-round. An explicit offset also works on Windows without tzdata.
INDIA_TIME = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")


class QuestionInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None
    model_id: str | None = Field(default=None, max_length=100, pattern=r"^[a-z][a-z0-9-]+$")
    mode: Literal["answer", "investigate"] = "answer"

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
    conversation_id: UUID
    question: str
    status: Literal["accepted", "queued", "running", "completed", "failed", "cancelled"]
    created_at: datetime
    phase: str
    failure: str | None = None
    answer: Answer | None = None
    citations: list[Citation] = Field(default_factory=list)
    model: str | None = None
    model_id: str | None = None
    provider: Provider | None = None
    generated: bool = False
    memory_used: bool = False
    mode: Literal["answer", "investigate"] = "answer"
    investigation_searches: int = 0
    usage: dict[str, object] = Field(default_factory=dict)


async def view(run: QuestionRun, owner: UUID, session: Session) -> RunView:
    result = RunView.model_validate(run)
    if run.execution:
        execution = Execution.model_validate(run.execution)
        result.model = execution.model.name
        result.model_id = execution.model.id
        result.provider = execution.model.provider
        result.generated = "generation" in execution.usage
        result.memory_used = execution.memory_used
        result.mode = "investigate" if execution.workflow == INVESTIGATION_WORKFLOW else "answer"
        result.investigation_searches = sum(step.searched for step in execution.investigation_steps)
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
    admission = await session.execute(
        select(Account.memory_enabled, Account.memory_revision)
        .where(Account.id == owner)
        .with_for_update()
    )
    existing = await session.scalar(
        select(QuestionRun).where(
            QuestionRun.owner_id == owner,
            QuestionRun.idempotency_key == idempotency_key,
        )
    )
    if existing is not None and (
        existing.collection_id != collection_id
        or existing.question != payload.question
        or (
            (
                Execution.model_validate(existing.execution).workflow == INVESTIGATION_WORKFLOW
                if existing.execution
                else False
            )
            != (payload.mode == "investigate")
        )
        or (
            payload.model_id is not None
            and (
                not existing.execution
                or Execution.model_validate(existing.execution).model.id != payload.model_id
            )
        )
        or (
            payload.conversation_id is not None
            and existing.conversation_id != payload.conversation_id
        )
    ):
        raise HTTPException(
            409,
            "This request key was already used for a different question, "
            "collection, model or mode.",
        )
    day, now, allowance = await current_allowance(
        owner, session, request.app.state.settings.daily_question_limit
    )
    if existing is not None:
        response.status_code = 200
        return Submission(run=await view(existing, owner, session), allowance=allowance)
    if payload.conversation_id is not None:
        await require_conversation(collection_id, payload.conversation_id, owner, session)
        active = await session.scalar(
            select(QuestionRun.id).where(
                QuestionRun.conversation_id == payload.conversation_id,
                QuestionRun.status.in_(("queued", "running")),
            )
        )
        if active is not None:
            raise HTTPException(
                409, "Wait for this conversation's current answer before following up."
            )
    if allowance.remaining == 0:
        raise HTTPException(
            429,
            detail={
                "message": "Daily question allowance reached.",
                "allowance": allowance.model_dump(mode="json"),
            },
            headers={"Retry-After": str(max(1, ceil((allowance.resets_at - now).total_seconds())))},
        )
    catalog, choices = configured_models()
    model = next(
        (
            entry
            for entry in choices
            if entry.id == (payload.model_id or catalog.default_generation)
        ),
        None,
    )
    if model is None:
        raise HTTPException(422, "Selected generation model is unavailable. Refresh model choices.")
    conversation_id = payload.conversation_id
    if conversation_id is None:
        conversation = Conversation(
            owner_id=owner,
            collection_id=collection_id,
            title=payload.question[:120],
            created_at=now,
        )
        session.add(conversation)
        await session.flush()
        conversation_id = conversation.id
    context_ids = list(
        await session.scalars(
            select(QuestionRun.id)
            .where(
                QuestionRun.conversation_id == conversation_id,
                QuestionRun.owner_id == owner,
                QuestionRun.status == "completed",
            )
            .order_by(QuestionRun.id.desc())
            .limit(3)
        )
    )
    enabled, revision = admission.one()
    run = QuestionRun(
        conversation_id=conversation_id,
        owner_id=owner,
        collection_id=collection_id,
        idempotency_key=idempotency_key,
        question=payload.question,
        quota_day=day,
        created_at=now,
        status="queued",
        execution=Execution(
            workflow=INVESTIGATION_WORKFLOW if payload.mode == "investigate" else WORKFLOW,
            model=model,
            context_run_ids=list(reversed(context_ids)),
            memory_revision=revision if enabled else None,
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


class ConversationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    collection_id: UUID
    title: str
    created_at: datetime


class ConversationPage(BaseModel):
    items: list[ConversationView]
    next_before: UUID | None


class HistoryPage(BaseModel):
    items: list[RunView]
    next_before: UUID | None


async def require_conversation(
    collection: UUID, conversation: UUID, owner: UUID, session: Session
) -> Conversation:
    row = await session.scalar(
        select(Conversation).where(
            Conversation.id == conversation,
            Conversation.collection_id == collection,
            Conversation.owner_id == owner,
        )
    )
    if row is None:
        raise HTTPException(404, "Conversation not found.")
    return row


@router.get("/collections/{collection_id}/conversations")
async def list_conversations(
    collection_id: UUID,
    owner: Owner,
    session: Session,
    response: Response,
    before: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=25)] = 20,
) -> ConversationPage:
    await require_collection(collection_id, owner, session)
    statement = select(Conversation).where(
        Conversation.collection_id == collection_id, Conversation.owner_id == owner
    )
    if before is not None:
        statement = statement.where(Conversation.id < before)
    rows = (
        await session.scalars(statement.order_by(Conversation.id.desc()).limit(limit + 1))
    ).all()
    response.headers["Cache-Control"] = "no-store"
    return ConversationPage(
        items=[ConversationView.model_validate(row) for row in rows[:limit]],
        next_before=rows[limit - 1].id if len(rows) > limit else None,
    )


@router.get("/collections/{collection_id}/conversations/{conversation_id}/questions")
async def conversation_history(
    collection_id: UUID,
    conversation_id: UUID,
    owner: Owner,
    session: Session,
    response: Response,
    before: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=25)] = 20,
) -> HistoryPage:
    await require_collection(collection_id, owner, session)
    await require_conversation(collection_id, conversation_id, owner, session)
    statement = select(QuestionRun).where(
        QuestionRun.conversation_id == conversation_id, QuestionRun.owner_id == owner
    )
    if before is not None:
        statement = statement.where(QuestionRun.id < before)
    rows = (await session.scalars(statement.order_by(QuestionRun.id.desc()).limit(limit + 1))).all()
    response.headers["Cache-Control"] = "no-store"
    return HistoryPage(
        items=[await view(row, owner, session) for row in rows[:limit]],
        next_before=rows[limit - 1].id if len(rows) > limit else None,
    )
