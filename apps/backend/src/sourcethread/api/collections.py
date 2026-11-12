from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select, update

from sourcethread.api.accounts import Owner, Session
from sourcethread.db.models import Collection

router = APIRouter(prefix="/api/v1/collections", tags=["collections"])


class CollectionName(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$"
        ),
    ]


class CollectionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str


class CollectionPage(BaseModel):
    items: list[CollectionView]
    next_before: UUID | None


@router.get("")
async def list_collections(
    owner: Owner,
    session: Session,
    before: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> CollectionPage:
    statement = select(Collection).where(Collection.owner_id == owner)
    if before is not None:
        statement = statement.where(Collection.id < before)
    rows = (await session.scalars(statement.order_by(Collection.id.desc()).limit(limit + 1))).all()
    items = [CollectionView.model_validate(row) for row in rows[:limit]]
    return CollectionPage(items=items, next_before=items[-1].id if len(rows) > limit else None)


@router.post("", status_code=201)
async def create_collection(body: CollectionName, owner: Owner, session: Session) -> CollectionView:
    collection = Collection(owner_id=owner, name=body.name)
    session.add(collection)
    await session.flush()
    return CollectionView.model_validate(collection)


@router.get("/{collection_id}")
async def open_collection(collection_id: UUID, owner: Owner, session: Session) -> CollectionView:
    row = await session.scalar(
        select(Collection).where(Collection.id == collection_id, Collection.owner_id == owner)
    )
    if row is None:
        raise HTTPException(404, "Collection not found.")
    return CollectionView.model_validate(row)


@router.patch("/{collection_id}")
async def rename_collection(
    collection_id: UUID, body: CollectionName, owner: Owner, session: Session
) -> CollectionView:
    row = await session.scalar(
        update(Collection)
        .where(Collection.id == collection_id, Collection.owner_id == owner)
        .values(name=body.name)
        .returning(Collection)
    )
    if row is None:
        raise HTTPException(404, "Collection not found.")
    return CollectionView.model_validate(row)
