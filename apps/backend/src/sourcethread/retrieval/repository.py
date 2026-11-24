"""Resolve ownership and current versions in short transactions around external work."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from sourcethread.indexing.config import Profile
from sourcethread.indexing.lexical import FORMAT, LexicalIndex
from sourcethread.retrieval.contracts import Evidence, RetrievalError, Snapshot
from sourcethread.retrieval.ranking import Ranked


class EvidenceRepository:
    def __init__(self, engine: AsyncEngine, max_passages: int = 5000) -> None:
        self.engine = engine
        self.max_passages = max_passages

    async def snapshot(self, owner: UUID, collection: UUID, config: Profile) -> Snapshot:
        async with self.engine.connect() as db:
            row = (
                await db.execute(
                    text("""
                SELECT i.status, i.revision, i.indexed_revision, g.id, g.configuration_hash,
                       g.status AS generation_status, g.revision AS generation_revision,
                       g.owner_id, g.collection_id, g.lexical, g.passage_count
                FROM app.collections c
                LEFT JOIN app.collection_indexes i ON i.collection_id=c.id
                LEFT JOIN app.index_generations g ON g.id=i.active_generation
                WHERE c.id=:collection AND c.owner_id=:owner
            """),
                    {"collection": collection, "owner": owner},
                )
            ).one_or_none()
        if row is None:
            raise RetrievalError("collection_not_found")
        if (
            row.status != "ready"
            or row.generation_status != "ready"
            or row.indexed_revision != row.revision
            or row.generation_revision != row.revision
        ):
            raise RetrievalError("index_not_ready")
        if row.owner_id != owner or row.collection_id != collection:
            raise RetrievalError("index_invalid")
        if row.configuration_hash != config.fingerprint:
            raise RetrievalError("index_incompatible_rebuild_required")
        try:
            lexical = LexicalIndex.model_validate(row.lexical)
            if (
                lexical.format != FORMAT
                or len(lexical.documents) != row.passage_count
                or not 0 <= row.passage_count <= self.max_passages
            ):
                raise ValueError("Invalid snapshot")
            for key in lexical.documents:
                if str(UUID(key)) != key:
                    raise ValueError("Invalid passage ID")
        except (ValueError, TypeError):
            raise RetrievalError("index_invalid") from None
        return Snapshot(row.id, collection, owner, row.revision, config, lexical)

    async def resolve(self, snapshot: Snapshot, ranked: list[Ranked]) -> list[Evidence]:
        async with self.engine.begin() as db:
            # Mutation paths take this same row lock. It protects the state check and
            # passage read as a unit; it is released before returning or doing network IO.
            current = (
                await db.execute(
                    text("""
                SELECT i.collection_id FROM app.collection_indexes i
                JOIN app.collections c ON c.id=i.collection_id
                JOIN app.index_generations g ON g.id=i.active_generation
                WHERE c.id=:collection AND c.owner_id=:owner AND i.status='ready'
                  AND i.revision=:revision AND i.indexed_revision=:revision
                  AND i.active_generation=:generation AND g.status='ready'
                  AND g.configuration_hash=:config AND g.owner_id=:owner
                  AND g.collection_id=:collection AND g.revision=:revision
                FOR SHARE OF i
            """),
                    {
                        "collection": snapshot.collection_id,
                        "owner": snapshot.owner_id,
                        "revision": snapshot.revision,
                        "generation": snapshot.id,
                        "config": snapshot.configuration.fingerprint,
                    },
                )
            ).one_or_none()
            if current is None:
                raise RetrievalError("index_changed_retry_required")
            if not ranked:
                return []
            rows = (
                await db.execute(
                    text("""
                SELECT p.id AS passage_id, p.source_id, p.source_sha256, s.filename,
                       p.body, p.ordinal, p.page_number, s.citation_url,
                       p.start_byte, p.end_byte, p.start_line, p.end_line
                FROM app.passages p JOIN app.sources s ON s.id=p.source_id
                WHERE s.collection_id=:collection AND p.source_sha256=s.sha256
                  AND p.id=ANY(CAST(:ids AS uuid[]))
            """),
                    {"collection": snapshot.collection_id, "ids": [item.id for item in ranked]},
                )
            ).mappings()
            passages = {row["passage_id"]: row for row in rows}
            if len(passages) != len(ranked):
                raise RetrievalError("evidence_changed_retry_required")
            return [
                Evidence(
                    **passages[item.id],
                    rrf_score=item.score,
                    dense_rank=item.dense_rank,
                    lexical_rank=item.lexical_rank,
                )
                for item in ranked
            ]
