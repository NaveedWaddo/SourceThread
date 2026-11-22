"""PostgreSQL owns jobs, revisions, and the pointer to a complete pair of indexes."""

import hashlib
import json
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from sourcethread.indexing.config import Profile
from sourcethread.indexing.lexical import LexicalIndex
from sourcethread.indexing.queue import INVALIDATE

LEASE_SECONDS = 300
MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class Document:
    id: UUID
    source_id: UUID
    checksum: str
    body: str = field(repr=False)


@dataclass(frozen=True)
class Job:
    id: UUID  # The generation ID is also the fencing token for this attempt.
    collection_id: UUID
    owner_id: UUID
    revision: int
    configuration: Profile
    documents: tuple[Document, ...] = field(repr=False)
    manifest: str
    previous: UUID | None


def documents(db: Connection, collection_id: UUID, limit: int) -> tuple[Document, ...]:
    rows = db.execute(
        text("""
        SELECT p.id, p.source_id, p.source_sha256, p.body
        FROM app.passages p JOIN app.sources s ON s.id=p.source_id
        WHERE s.collection_id=:collection_id AND p.source_sha256=s.sha256
        ORDER BY p.id LIMIT :limit
    """),
        {"collection_id": collection_id, "limit": limit},
    )
    # Failed/pending web refreshes keep their last successful extracted passages.
    return tuple(Document(row.id, row.source_id, row.source_sha256, row.body) for row in rows)


def manifest(documents: tuple[Document, ...]) -> str:
    entries = [
        (str(p.id), str(p.source_id), p.checksum, hashlib.sha256(p.body.encode()).hexdigest())
        for p in documents
    ]
    return hashlib.sha256(json.dumps(entries).encode()).hexdigest()


def enqueue(
    engine: Engine, configuration: Profile, collection_id: UUID | None, *, rebuild: bool = False
) -> int:
    """Explicit backfill/retry. Repeated calls leave current ready and active jobs alone."""
    with engine.begin() as db:
        # Serialize backfill against source invalidation through the same state rows.
        collections = list(
            db.scalars(
                text("""
            SELECT id FROM app.collections WHERE (CAST(:id AS uuid) IS NULL OR id=:id)
            ORDER BY id
        """),
                {"id": collection_id},
            )
        )
        if collection_id is not None and not collections:
            raise ValueError("Collection not found")
        queued = 0
        for key in collections:
            inserted = db.execute(
                text("""
                INSERT INTO app.collection_indexes (collection_id) VALUES (:id)
                ON CONFLICT DO NOTHING RETURNING collection_id
            """),
                {"id": key},
            ).one_or_none()
            if inserted is not None:
                queued += 1
                continue
            row = db.execute(
                text("""
                SELECT i.status, g.configuration_hash FROM app.collection_indexes i
                LEFT JOIN app.index_generations g ON g.id=i.active_generation
                WHERE i.collection_id=:id FOR UPDATE OF i
            """),
                {"id": key},
            ).one()
            if row.status in {"queued", "processing"}:
                continue
            if (
                rebuild
                or row.status == "failed"
                or row.configuration_hash != configuration.fingerprint
            ):
                db.execute(INVALIDATE, {"collection_id": key})
                queued += 1
        return queued


def claim(
    engine: Engine, configuration: Profile, max_passages: int
) -> Job | Literal["failed"] | None:
    with engine.begin() as db:
        row = db.execute(
            text("""
            SELECT i.*, c.owner_id FROM app.collection_indexes i
            JOIN app.collections c ON c.id=i.collection_id
            WHERE i.status='queued' OR (i.status='processing' AND i.lease_until<=clock_timestamp())
            ORDER BY i.updated_at, i.collection_id LIMIT 1 FOR UPDATE OF i SKIP LOCKED
        """)
        ).one_or_none()
        if row is None:
            return None
        snapshot = documents(db, row.collection_id, max_passages + 1)
        if row.attempts >= MAX_ATTEMPTS or len(snapshot) > max_passages:
            error = (
                "Indexing attempt limit reached; retry explicitly."
                if row.attempts >= MAX_ATTEMPTS
                else "Collection exceeds the configured indexing passage limit."
            )
            db.execute(
                text("""
                UPDATE app.collection_indexes SET status='failed', failure=:error,
                    lease_id=NULL, lease_until=NULL, updated_at=clock_timestamp()
                WHERE collection_id=:id
            """),
                {"id": row.collection_id, "error": error},
            )
            return "failed"
        key = uuid4()
        db.execute(
            text("""
            UPDATE app.collection_indexes SET status='processing', attempts=attempts+1,
                lease_id=:key, lease_until=clock_timestamp()+make_interval(secs => :seconds),
                failure=NULL, updated_at=clock_timestamp() WHERE collection_id=:id
        """),
            {"id": row.collection_id, "key": key, "seconds": LEASE_SECONDS},
        )
        digest = manifest(snapshot)
        db.execute(
            text("""
            INSERT INTO app.index_generations
                (id, collection_id, owner_id, revision, configuration_hash,
                 manifest_hash, passage_count)
            VALUES (:key, :collection, :owner, :revision, :config, :manifest, :count)
        """),
            {
                "key": key,
                "collection": row.collection_id,
                "owner": row.owner_id,
                "revision": row.revision,
                "config": configuration.fingerprint,
                "manifest": digest,
                "count": len(snapshot),
            },
        )
        previous = db.scalar(
            text("""
            SELECT id FROM app.index_generations
            WHERE id=:id AND status='ready' AND configuration_hash=:config
              AND collection_id=:collection AND owner_id=:owner
        """),
            {
                "id": row.active_generation,
                "config": configuration.fingerprint,
                "collection": row.collection_id,
                "owner": row.owner_id,
            },
        )
        return Job(
            key,
            row.collection_id,
            row.owner_id,
            row.revision,
            configuration,
            snapshot,
            digest,
            previous,
        )


def renew(engine: Engine, job: Job) -> bool:
    with engine.begin() as db:
        return (
            db.execute(
                text("""
            UPDATE app.collection_indexes
            SET lease_until=clock_timestamp()+make_interval(secs => :seconds)
            WHERE collection_id=:id AND status='processing' AND lease_id=:key
              AND revision=:revision AND lease_until>clock_timestamp() RETURNING collection_id
        """),
                {
                    "id": job.collection_id,
                    "key": job.id,
                    "revision": job.revision,
                    "seconds": LEASE_SECONDS,
                },
            ).one_or_none()
            is not None
        )


def finish(
    engine: Engine, job: Job, lexical: LexicalIndex | None, *, failure: str | None = None
) -> bool:
    # One commit publishes BOTH complete indexes. Network calls never hold this lock.
    with engine.begin() as db:
        current = db.execute(
            text("""
            SELECT collection_id FROM app.collection_indexes WHERE collection_id=:id
              AND status='processing' AND lease_id=:key AND revision=:revision
              AND lease_until>clock_timestamp() FOR UPDATE
        """),
            {"id": job.collection_id, "key": job.id, "revision": job.revision},
        ).one_or_none()
        if current is None:
            return False
        if (
            failure is None
            and manifest(documents(db, job.collection_id, len(job.documents) + 1)) != job.manifest
        ):
            failure = "Source snapshot changed; retry indexing."
        if failure is None and lexical is None:
            raise ValueError("A successful publication requires a lexical index")
        db.execute(
            text("""
            UPDATE app.index_generations SET status=:status, lexical=CAST(:lexical AS jsonb)
            WHERE id=:key
        """),
            {
                "key": job.id,
                "status": "garbage" if failure else "ready",
                "lexical": lexical.model_dump_json()
                if lexical is not None and not failure
                else None,
            },
        )
        db.execute(
            text("""
            UPDATE app.collection_indexes SET status=:status, failure=:failure,
                lease_id=NULL, lease_until=NULL, updated_at=clock_timestamp(),
                active_generation=CASE WHEN :success THEN :key ELSE active_generation END,
                indexed_revision=CASE WHEN :success THEN :revision ELSE indexed_revision END
            WHERE collection_id=:id
        """),
            {
                "id": job.collection_id,
                "key": job.id,
                "revision": job.revision,
                "status": "failed" if failure else "ready",
                "failure": failure,
                "success": not failure,
            },
        )
        if failure is None:
            db.execute(
                text("""
                UPDATE app.index_generations SET status='garbage', lexical=NULL
                WHERE collection_id=:id AND id<>:key
            """),
                {"id": job.collection_id, "key": job.id},
            )
        return failure is None


def garbage(engine: Engine, limit: int = 20) -> list[UUID]:
    with engine.begin() as db:
        # Keep cleanup tombstones: a timed-out process can complete a late external write.
        db.execute(
            text("""
            UPDATE app.index_generations g SET status='garbage', lexical=NULL
            WHERE status<>'garbage' AND NOT EXISTS (
                SELECT 1 FROM app.collection_indexes i WHERE i.collection_id=g.collection_id
                AND (i.active_generation=g.id OR (i.lease_id=g.id AND i.status='processing'
                    AND i.revision=g.revision AND i.lease_until>clock_timestamp())))
        """)
        )
        return list(
            db.scalars(
                text("""
            SELECT id FROM app.index_generations WHERE status='garbage'
            ORDER BY last_cleanup_at NULLS FIRST, created_at LIMIT :limit
        """),
                {"limit": limit},
            )
        )


def cleaned(engine: Engine, generation: UUID) -> None:
    with engine.begin() as db:
        db.execute(
            text("""
            UPDATE app.index_generations SET last_cleanup_at=clock_timestamp()
            WHERE id=:id AND status='garbage'
        """),
            {"id": generation},
        )
