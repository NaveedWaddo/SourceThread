"""Upload, import and manage sources in private collections."""

import asyncio
import hashlib
import unicodedata
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import unquote, urlsplit
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from sourcethread.answers.evidence import INVALIDATE_ANSWERS
from sourcethread.api.accounts import Owner, Session
from sourcethread.db.models import Collection, Source
from sourcethread.indexing.queue import CLEAR_ACTIVE, INVALIDATE, PURGE
from sourcethread.web_import import page_url

router = APIRouter(prefix="/api/v1/collections/{collection_id}/sources", tags=["sources"])
MAX_BYTES = 256 * 1024
PDF_BYTES = 4 * 1024 * 1024


class SourceView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    filename: str
    byte_size: int
    status: Literal["queued", "processing", "ready", "failed"]
    passage_count: int
    kind: Literal["text", "pdf", "web"]
    url: str | None
    indexed_at: datetime | None
    failure: str | None


VIEW_COLUMNS = (
    Source.id,
    Source.filename,
    Source.byte_size,
    Source.status,
    Source.passage_count,
    Source.kind,
    Source.url,
    Source.indexed_at,
    Source.failure,
)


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
        or not name.lower().endswith((".txt", ".pdf"))
        or not name[:-4].strip()
    ):
        raise HTTPException(422, "Choose a .txt or .pdf file with a valid filename.")
    return name


async def read_upload(request: Request, kind: str) -> bytes:
    mime = "application/pdf" if kind == "pdf" else "text/plain"
    limit = PDF_BYTES if kind == "pdf" else MAX_BYTES
    if request.headers.get("content-type", "").split(";")[0].lower().strip() != mime:
        raise HTTPException(415, f"Use {mime}.")
    size = request.headers.get("content-length")
    if size is not None and (not size.isascii() or not size.isdigit() or len(size) > 18):
        raise HTTPException(400, "Invalid upload length.")
    if size is not None and int(size) > limit:
        raise HTTPException(413, f"The file exceeds {limit // 1024} KiB.")
    data = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                if len(data) + len(chunk) > limit:
                    raise HTTPException(413, f"The file exceeds {limit // 1024} KiB.")
                data.extend(chunk)
    except TimeoutError:
        raise HTTPException(408, "Upload timed out.") from None
    if kind == "pdf":
        if not data.startswith(b"%PDF-"):
            raise HTTPException(422, "Choose a valid PDF.")
        return bytes(data)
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
        "requestBody": {
            "required": True,
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in ("text/plain", "application/pdf")
            },
        }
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
    kind = "pdf" if name.lower().endswith(".pdf") else "text"
    data = await read_upload(request, kind)
    checksum = hashlib.sha256(data).hexdigest()
    stmt = insert(Source).values(
        collection_id=collection_id,
        filename=name,
        kind=kind,
        sha256=checksum,
        byte_size=len(data),
        content=data,
    )
    columns = VIEW_COLUMNS
    row = (
        await session.execute(
            stmt.on_conflict_do_nothing(
                index_elements=[Source.collection_id, Source.filename, Source.sha256],
                index_where=Source.url.is_(None),
            ).returning(*columns)
        )
    ).one_or_none()
    if row is None:
        # Identical retries, including concurrent submissions, return the original source.
        row = (
            await session.execute(
                select(*columns)
                .where(
                    Source.collection_id == collection_id,
                    Source.url.is_(None),
                    Source.filename == name,
                    Source.sha256 == checksum,
                )
                .with_for_update(read=True)
            )
        ).one_or_none()
        if row is None:
            raise HTTPException(409, "Source was removed during upload. Submit it again.")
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
    stmt = select(*VIEW_COLUMNS).where(Source.collection_id == collection_id)
    if before:
        stmt = stmt.where(Source.id < before)
    rows = (await session.execute(stmt.order_by(Source.id.desc()).limit(limit + 1))).all()
    items = [SourceView.model_validate(row) for row in rows[:limit]]
    return SourcePage(items=items, next_before=items[-1].id if len(rows) > limit else None)


class WebInput(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


@router.post("/web", status_code=201)
async def import_web(
    collection_id: UUID, payload: WebInput, owner: Owner, session: Session, response: Response
) -> SourceView:
    await require_collection(collection_id, owner, session)
    try:
        url = page_url(payload.url.strip())
    except ValueError:
        raise HTTPException(422, "Enter a valid public page URL.") from None
    stmt = insert(Source).values(
        collection_id=collection_id,
        filename=urlsplit(url).netloc[:240],
        kind="web",
        url=url,
        content=b"",
        byte_size=0,
        sha256=hashlib.sha256(b"").hexdigest(),
    )
    row = (
        await session.execute(
            stmt.on_conflict_do_nothing(constraint="uq_sources_url").returning(*VIEW_COLUMNS)
        )
    ).one_or_none()
    if row is None:
        row = (
            await session.execute(
                select(*VIEW_COLUMNS)
                .where(Source.collection_id == collection_id, Source.url == url)
                .with_for_update(read=True)
            )
        ).one_or_none()
        if row is None:
            raise HTTPException(409, "Page was removed during import. Submit it again.")
        response.status_code = 200
    return SourceView.model_validate(row)


async def lock_source(
    collection_id: UUID, source_id: UUID, owner: UUID, session: Session
) -> Source:
    source = await session.scalar(
        select(Source)
        .join(Collection, Source.collection_id == Collection.id)
        .where(Source.id == source_id, Collection.id == collection_id, Collection.owner_id == owner)
        .with_for_update(of=Source)
    )
    if source is None:
        raise HTTPException(404, "Source not found.")
    return source


@router.post("/{source_id}/{operation}")
async def schedule_source(
    collection_id: UUID,
    source_id: UUID,
    operation: Literal["retry", "refresh"],
    owner: Owner,
    session: Session,
) -> SourceView:
    source = await lock_source(collection_id, source_id, owner, session)
    if operation == "refresh" and source.kind != "web":
        raise HTTPException(409, "Only web pages can be fetched again.")
    if source.status in {"queued", "processing"}:
        return SourceView.model_validate(source)
    if operation == "retry" and source.status != "failed":
        raise HTTPException(409, "Only failed sources can be retried.")
    source.status = "queued"
    source.attempts = 0
    source.failure = None
    await session.flush()
    return SourceView.model_validate(source)


@router.delete("/{source_id}", status_code=204)
async def remove_source(
    collection_id: UUID, source_id: UUID, owner: Owner, session: Session
) -> Response:
    source = await lock_source(collection_id, source_id, owner, session)
    parameters = {"collection_id": collection_id}
    await session.execute(INVALIDATE, parameters)
    await session.execute(PURGE, parameters)
    await session.execute(CLEAR_ACTIVE, parameters)
    await session.execute(INVALIDATE_ANSWERS, parameters | {"source_id": source_id})
    await session.delete(source)
    return Response(status_code=204)
