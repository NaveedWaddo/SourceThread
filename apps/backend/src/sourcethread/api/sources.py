"""Upload and list private UTF-8 text sources. The request body is the original file."""

import asyncio
import hashlib
import unicodedata
from typing import Annotated, Literal
from urllib.parse import unquote
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from sourcethread.api.accounts import Owner, Session
from sourcethread.db.models import Collection, Source

router = APIRouter(prefix="/api/v1/collections/{collection_id}/sources", tags=["sources"])
MAX_BYTES = 256 * 1024


class SourceView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    filename: str
    byte_size: int
    status: Literal["queued", "processing", "ready", "failed"]
    passage_count: int


class SourcePage(BaseModel):
    items: list[SourceView]
    next_before: UUID | None


async def require_collection(collection_id: UUID, owner: UUID, session: Session) -> None:
    found = await session.scalar(
        select(Collection.id).where(Collection.id == collection_id, Collection.owner_id == owner)
    )
    if found is None:
        raise HTTPException(404, "Collection not found.")


def filename_from_header(value: str) -> str:
    try:
        name = unicodedata.normalize("NFC", unquote(value, errors="strict")).strip()
    except UnicodeError:
        raise HTTPException(422, "Invalid filename.") from None
    if (
        not 1 <= len(name) <= 240
        or not name.isprintable()
        or "/" in name
        or "\\" in name
        or not name.lower().endswith(".txt")
        or not name[:-4].strip()
    ):
        raise HTTPException(422, "Choose a .txt file with a valid filename.")
    return name


async def read_text_file(request: Request) -> bytes:
    if request.headers.get("content-type", "").split(";")[0].lower().strip() != "text/plain":
        raise HTTPException(415, "Use text/plain.")
    size = request.headers.get("content-length")
    if size is not None and (not size.isascii() or not size.isdigit() or len(size) > 18):
        raise HTTPException(400, "Invalid upload length.")
    if size is not None and int(size) > MAX_BYTES:
        raise HTTPException(413, "The file exceeds 256 KiB.")
    data = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                if len(data) + len(chunk) > MAX_BYTES:
                    raise HTTPException(413, "The file exceeds 256 KiB.")
                data.extend(chunk)
    except TimeoutError:
        raise HTTPException(408, "Upload timed out.") from None
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(422, "Choose a UTF-8 text file.") from None
    if not content.strip() or any(
        ord(c) < 32 and c not in "\t\r\n" or c == "\x7f" for c in content
    ):
        raise HTTPException(422, "Choose a nonempty plain-text file.")
    return bytes(data)


@router.post(
    "",
    response_model=SourceView,
    status_code=201,
    openapi_extra={
        "requestBody": {"required": True, "content": {"text/plain": {"schema": {"type": "string"}}}}
    },
)
async def upload_source(
    collection_id: UUID,
    owner: Owner,
    session: Session,
    request: Request,
    response: Response,
    filename: Annotated[
        str,
        Header(alias="X-Filename", max_length=3000, description="Percent-encoded UTF-8 filename"),
    ],
) -> SourceView:
    await require_collection(collection_id, owner, session)
    name = filename_from_header(filename)
    data = await read_text_file(request)
    checksum = hashlib.sha256(data).hexdigest()
    stmt = insert(Source).values(
        collection_id=collection_id,
        filename=name,
        sha256=checksum,
        byte_size=len(data),
        content=data,
    )
    columns = (Source.id, Source.filename, Source.byte_size, Source.status, Source.passage_count)
    row = (
        await session.execute(
            stmt.on_conflict_do_nothing(constraint="uq_sources_upload").returning(*columns)
        )
    ).one_or_none()
    if row is None:
        # Identical retries, including concurrent submissions, return the original source.
        row = (
            await session.execute(
                select(*columns).where(
                    Source.collection_id == collection_id,
                    Source.filename == name,
                    Source.sha256 == checksum,
                )
            )
        ).one()
        response.status_code = 200
    return SourceView.model_validate(row)


@router.get("")
async def list_sources(
    collection_id: UUID,
    owner: Owner,
    session: Session,
    before: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> SourcePage:
    await require_collection(collection_id, owner, session)
    stmt = select(
        Source.id, Source.filename, Source.byte_size, Source.status, Source.passage_count
    ).where(Source.collection_id == collection_id)
    if before:
        stmt = stmt.where(Source.id < before)
    rows = (await session.execute(stmt.order_by(Source.id.desc()).limit(limit + 1))).all()
    items = [SourceView.model_validate(row) for row in rows[:limit]]
    return SourcePage(items=items, next_before=items[-1].id if len(rows) > limit else None)
