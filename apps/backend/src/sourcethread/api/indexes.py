"""Owner-visible indexing state, distinct from source extraction state."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from sourcethread.api.accounts import Owner, Session
from sourcethread.api.sources import require_collection

router = APIRouter(prefix="/api/v1/collections", tags=["indexes"])


class IndexStatus(BaseModel):
    status: Literal["not_indexed", "queued", "processing", "ready", "failed"]
    revision: int | None = None
    indexed_revision: int | None = None
    passage_count: int | None = None
    failure: str | None = None


@router.get("/{collection_id}/index")
async def index_status(collection_id: UUID, owner: Owner, session: Session) -> IndexStatus:
    await require_collection(collection_id, owner, session)
    row = (
        await session.execute(
            text("""
        SELECT i.status, i.revision, i.indexed_revision, i.failure,
               CASE WHEN i.status='ready' THEN g.passage_count ELSE NULL END AS passage_count
        FROM app.collection_indexes i
        LEFT JOIN app.index_generations g ON g.id=i.active_generation
        WHERE i.collection_id=:id
    """),
            {"id": collection_id},
        )
    ).one_or_none()
    return IndexStatus(**row._mapping) if row else IndexStatus(status="not_indexed")
