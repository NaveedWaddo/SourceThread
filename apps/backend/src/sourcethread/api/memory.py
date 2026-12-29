"""User-entered account notes. Only authenticated users can change their own memory."""

from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StrictBool, StringConstraints
from sqlalchemy import func, select

from sourcethread.api.accounts import Owner, Session
from sourcethread.db.models import Account, MemoryNote

router = APIRouter(prefix="/api/v1/me/memory", tags=["memory"])
MAX_NOTES = 6


class MemorySwitch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


class NoteInput(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    kind: Literal["preference", "background"]
    body: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=240, pattern=r"^[^\x00-\x1f\x7f]+$"
        ),
    ]


class NoteView(NoteInput):
    id: UUID


class MemoryView(BaseModel):
    enabled: bool
    limit: int
    items: list[NoteView]


async def lock_account(session: Session, owner: UUID) -> Account:
    # Same lock as question admission. Concurrent writes cannot exceed the prompt budget.
    return (
        await session.scalars(select(Account).where(Account.id == owner).with_for_update())
    ).one()


async def owned_note(session: Session, owner: UUID, note_id: UUID) -> MemoryNote:
    note = await session.scalar(
        select(MemoryNote).where(MemoryNote.owner_id == owner, MemoryNote.id == note_id)
    )
    if note is None:
        raise HTTPException(404, "Memory note not found.")
    return note


@router.get("")
async def read_memory(owner: Owner, session: Session) -> MemoryView:
    rows = (
        await session.execute(
            select(Account.memory_enabled, MemoryNote)
            .outerjoin(MemoryNote, MemoryNote.owner_id == Account.id)
            .where(Account.id == owner)
            .order_by(MemoryNote.id)
        )
    ).all()
    return MemoryView(
        enabled=rows[0][0],
        limit=MAX_NOTES,
        items=[NoteView.model_validate(note) for _, note in rows if note is not None],
    )


@router.put("")
async def set_memory(payload: MemorySwitch, owner: Owner, session: Session) -> MemorySwitch:
    account = await lock_account(session, owner)
    if account.memory_enabled != payload.enabled:
        account.memory_enabled = payload.enabled
        account.memory_revision = uuid4()
    return payload


@router.post("/notes", status_code=201)
async def add_note(
    payload: NoteInput, owner: Owner, session: Session, response: Response
) -> NoteView:
    account = await lock_account(session, owner)
    existing = await session.scalar(
        select(MemoryNote).where(
            MemoryNote.owner_id == owner,
            MemoryNote.kind == payload.kind,
            MemoryNote.body == payload.body,
        )
    )
    if existing is not None:
        response.status_code = 200
        return NoteView.model_validate(existing)
    count = await session.scalar(
        select(func.count()).select_from(MemoryNote).where(MemoryNote.owner_id == owner)
    )
    if count is not None and count >= MAX_NOTES:
        raise HTTPException(409, "Remove a note before adding another.")
    note = MemoryNote(owner_id=owner, kind=payload.kind, body=payload.body)
    session.add(note)
    account.memory_revision = uuid4()
    await session.flush()
    return NoteView.model_validate(note)


@router.put("/notes/{note_id}")
async def edit_note(note_id: UUID, payload: NoteInput, owner: Owner, session: Session) -> NoteView:
    account = await lock_account(session, owner)
    note = await owned_note(session, owner, note_id)
    if (note.kind, note.body) != (payload.kind, payload.body):
        note.kind, note.body = payload.kind, payload.body
        account.memory_revision = uuid4()
    return NoteView.model_validate(note)


@router.delete("/notes/{note_id}", status_code=204)
async def remove_note(note_id: UUID, owner: Owner, session: Session) -> None:
    account = await lock_account(session, owner)
    await session.delete(await owned_note(session, owner, note_id))
    account.memory_revision = uuid4()
