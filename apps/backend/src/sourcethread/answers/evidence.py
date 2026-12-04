"""Fresh citation resolution; source text is never kept in graph checkpoints."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from sourcethread.answers.contracts import Citation, Reference
from sourcethread.answers.journal import CLEAN_EXECUTION
from sourcethread.retrieval.contracts import RetrievalError


async def resolve(
    db: AsyncConnection | AsyncSession, owner: UUID, collection: UUID, refs: list[Reference]
) -> list[Citation]:
    if not refs:
        return []
    rows = (
        await db.execute(
            text("""
        SELECT p.id AS passage_id, p.source_id, p.source_sha256, p.body,
               s.filename, s.citation_url, p.page_number, p.start_line, p.end_line
        FROM app.passages p JOIN app.sources s ON s.id=p.source_id
        JOIN app.collections c ON c.id=s.collection_id
        WHERE c.id=:collection AND c.owner_id=:owner AND s.sha256=p.source_sha256
          AND p.id=ANY(CAST(:ids AS uuid[]))
    """),
            {"owner": owner, "collection": collection, "ids": [r.passage_id for r in refs]},
        )
    ).mappings()
    by_id = {row["passage_id"]: row for row in rows}
    result = []
    for index, ref in enumerate(refs, 1):
        row = by_id.get(ref.passage_id)
        if (
            row is None
            or row["source_id"] != ref.source_id
            or row["source_sha256"] != ref.source_sha256
        ):
            raise RetrievalError("evidence_unavailable")
        result.append(Citation(**row, label=f"S{index}"))
    return result


INVALIDATE_ANSWERS = text(f"""
    UPDATE app.question_runs q SET status='failed', phase='failed',
        failure='A source used by this answer changed or was deleted. Submit a new question.',
        answer=NULL, execution={CLEAN_EXECUTION}, lease_id=NULL, lease_until=NULL,
        finished_at=clock_timestamp()
    WHERE q.collection_id=:collection_id AND q.status<>'cancelled' AND EXISTS (
        SELECT 1 FROM jsonb_array_elements(COALESCE(q.execution->'references','[]'::jsonb)) r
        WHERE r->>'source_id'=CAST(:source_id AS text))
""")
