"""Private named views of canonical answers; saving never calls a model or uses quota."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select

from sourcethread.api.accounts import Owner, Session
from sourcethread.api.questions import RunView, view
from sourcethread.api.sources import require_collection
from sourcethread.db.models import QuestionRun, SavedReport

router = APIRouter(prefix="/api/v1/collections/{collection_id}", tags=["reports"])


class ReportTitle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # 120 Unicode code points, not UTF-16 units or user-perceived grapheme clusters.
    title: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$"
        ),
    ]


class ReportView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    run_id: UUID
    title: str
    created_at: datetime


class ReportDetail(ReportView):
    run: RunView


class ReportPage(BaseModel):
    items: list[ReportView]
    next_before: UUID | None


@router.post("/questions/{run_id}/report", status_code=201)
async def save_report(
    collection_id: UUID,
    run_id: UUID,
    payload: ReportTitle,
    owner: Owner,
    session: Session,
    response: Response,
) -> ReportView:
    # Serialize duplicate saves with source invalidation on the same canonical run.
    run = await session.scalar(
        select(QuestionRun)
        .where(
            QuestionRun.id == run_id,
            QuestionRun.collection_id == collection_id,
            QuestionRun.owner_id == owner,
        )
        .with_for_update()
    )
    if run is None:
        raise HTTPException(404, "Answer not found.")
    existing = await session.scalar(select(SavedReport).where(SavedReport.run_id == run_id))
    if existing is not None:
        # A retry must not rename an existing report or resurrect an invalidated answer.
        response.status_code = 200
        return ReportView.model_validate(existing)
    current = await view(run, owner, session)
    if (
        current.status != "completed"
        or current.answer is None
        or current.answer.outcome != "answered"
        or not current.citations
    ):
        raise HTTPException(409, "Only available, completed cited answers can be saved as reports.")
    report = SavedReport(run_id=run.id, title=payload.title)
    session.add(report)
    await session.flush()
    return ReportView.model_validate(report)


@router.get("/reports")
async def list_reports(
    collection_id: UUID,
    owner: Owner,
    session: Session,
    before: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ReportPage:
    await require_collection(collection_id, owner, session)
    statement = (
        select(SavedReport)
        .join(QuestionRun, QuestionRun.id == SavedReport.run_id)
        .where(QuestionRun.owner_id == owner, QuestionRun.collection_id == collection_id)
    )
    if before is not None:
        statement = statement.where(SavedReport.id < before)
    rows = (await session.scalars(statement.order_by(SavedReport.id.desc()).limit(limit + 1))).all()
    items = [ReportView.model_validate(row) for row in rows[:limit]]
    return ReportPage(items=items, next_before=items[-1].id if len(rows) > limit else None)


async def require_report(
    collection_id: UUID, report_id: UUID, owner: UUID, session: Session, *, lock: bool = False
) -> tuple[SavedReport, QuestionRun]:
    statement = (
        select(SavedReport, QuestionRun)
        .join(QuestionRun, QuestionRun.id == SavedReport.run_id)
        .where(
            SavedReport.id == report_id,
            QuestionRun.owner_id == owner,
            QuestionRun.collection_id == collection_id,
        )
    )
    if lock:
        statement = statement.with_for_update(of=SavedReport)
    row = (await session.execute(statement)).one_or_none()
    if row is None:
        raise HTTPException(404, "Report not found.")
    return row[0], row[1]


@router.get("/reports/{report_id}")
async def open_report(
    collection_id: UUID, report_id: UUID, owner: Owner, session: Session
) -> ReportDetail:
    report, run = await require_report(collection_id, report_id, owner, session)
    # Resolve current source versions exactly as conversation history does. No stale snapshot.
    return ReportDetail(
        **ReportView.model_validate(report).model_dump(), run=await view(run, owner, session)
    )


@router.patch("/reports/{report_id}")
async def rename_report(
    collection_id: UUID, report_id: UUID, payload: ReportTitle, owner: Owner, session: Session
) -> ReportView:
    report, _ = await require_report(collection_id, report_id, owner, session, lock=True)
    report.title = payload.title
    await session.flush()
    return ReportView.model_validate(report)


@router.delete("/reports/{report_id}", status_code=204)
async def delete_report(
    collection_id: UUID, report_id: UUID, owner: Owner, session: Session
) -> None:
    report, _ = await require_report(collection_id, report_id, owner, session, lock=True)
    await session.delete(report)
