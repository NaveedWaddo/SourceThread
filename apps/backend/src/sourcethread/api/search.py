"""Rank keyword matches in the signed-in owner's selected collection."""

from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text

from sourcethread.api.accounts import Owner, Session
from sourcethread.api.sources import require_collection

router = APIRouter(prefix="/api/v1/collections", tags=["search"])


class SearchInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(min_length=1, max_length=200)

    @field_validator("query")
    @classmethod
    def validate_terms(cls, value: str) -> str:
        if not value.isprintable() or not any(char.isalnum() for char in value):
            raise ValueError("Enter search terms containing a letter or number.")
        return value


class PassageHit(BaseModel):
    passage_id: UUID
    source_id: UUID
    source_sha256: str
    filename: str
    page_number: int | None
    citation_url: str | None
    body: str
    start_line: int
    end_line: int
    start_byte: int
    end_byte: int
    ordinal: int


class SearchResults(BaseModel):
    items: list[PassageHit]


@router.post("/{collection_id}/search")
async def search_passages(
    collection_id: UUID, payload: SearchInput, owner: Owner, session: Session
) -> SearchResults:
    await require_collection(collection_id, owner, session)
    rows = await session.execute(
        text("""
            SELECT p.id AS passage_id, s.id AS source_id, p.source_sha256, s.filename,
                   p.page_number, s.citation_url,
                   p.body, p.start_line, p.end_line, p.start_byte, p.end_byte, p.ordinal
            FROM app.collections c
            JOIN app.sources s ON s.collection_id = c.id
            JOIN app.passages p ON p.source_id = s.id AND p.source_sha256 = s.sha256
            CROSS JOIN plainto_tsquery('simple', :terms) AS q(terms)
            WHERE c.id = :collection AND c.owner_id = :owner AND s.passage_count > 0
              AND p.search_vector @@ q.terms
            ORDER BY ts_rank_cd(p.search_vector, q.terms) DESC, s.id, p.ordinal
            LIMIT 10
        """),
        {"terms": payload.query, "collection": collection_id, "owner": owner},
    )
    return SearchResults(items=[PassageHit.model_validate(row) for row in rows.mappings()])
