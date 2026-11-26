"""Run the private source ingestion worker with python -m sourcethread.worker."""

import argparse
import hashlib
import json
import logging
import subprocess
import sys
from dataclasses import asdict, dataclass
from time import sleep
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import create_engine, delete, insert, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from sourcethread.answers.evidence import INVALIDATE_ANSWERS
from sourcethread.core.config import load_settings
from sourcethread.db.models import SourcePassage
from sourcethread.db.runtime import CONNECT_ARGS
from sourcethread.indexing.queue import INVALIDATE
from sourcethread.passages import EXTRACTOR, Passage, extract
from sourcethread.web_import import ImportProblem

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
LEASE_SECONDS = 30


@dataclass(frozen=True)
class Claim:
    source_id: UUID
    lease_id: UUID
    content: bytes
    checksum: str
    size: int
    kind: str
    url: str | None


def claim_next(engine: Engine) -> Claim | Literal["exhausted"] | None:
    # Lock only during the claim. Another process can take a different row immediately.
    with engine.begin() as db:
        row = db.execute(
            text("""
            SELECT id, attempts FROM app.sources
            WHERE status IN ('queued','processing')
              AND (status='queued' OR lease_until <= clock_timestamp())
            ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED
        """)
        ).one_or_none()
        if row is None:
            return None
        if row.attempts >= MAX_ATTEMPTS:
            db.execute(
                text("""
                UPDATE app.sources SET status='failed', lease_id=NULL, lease_until=NULL,
                    failure='Worker attempt limit reached. Retry processing.' WHERE id=:id
            """),
                {"id": row.id},
            )
            return "exhausted"
        lease = uuid4()
        payload = db.execute(
            text("""
            UPDATE app.sources SET status='processing', attempts=attempts+1, lease_id=:lease,
                lease_until=clock_timestamp()+make_interval(secs => :seconds)
            WHERE id=:id RETURNING content, sha256, byte_size, kind, url
        """),
            {"id": row.id, "lease": lease, "seconds": LEASE_SECONDS},
        ).one()
        return Claim(
            row.id,
            lease,
            payload.content,
            payload.sha256,
            payload.byte_size,
            payload.kind,
            payload.url,
        )


def finish(
    engine: Engine,
    claim: Claim,
    passages: list[Passage],
    *,
    content: bytes | None = None,
    citation_url: str | None = None,
    failure: str | None = None,
) -> bool:
    checksum = hashlib.sha256(content).hexdigest() if content is not None else claim.checksum
    extractor = {"text": EXTRACTOR, "pdf": "pdf-page-v1", "web": "web-text-v1"}[claim.kind]
    # An expired worker must never overwrite a later attempt or publish late output.
    with engine.begin() as db:
        row = db.execute(
            text("""
            UPDATE app.sources SET status=:status,
                passage_count=CASE WHEN :count>0 THEN :count ELSE passage_count END,
                content=COALESCE(CAST(:content AS bytea),content),
                byte_size=COALESCE(octet_length(CAST(:content AS bytea)),byte_size),
                sha256=:digest, citation_url=COALESCE(:url,citation_url), failure=:error,
                indexed_at=CASE WHEN :count>0 THEN now() ELSE indexed_at END,
                lease_id=NULL, lease_until=NULL
            WHERE id=:id AND status='processing' AND lease_id=:lease
              AND lease_until > clock_timestamp() RETURNING id, collection_id
        """),
            {
                "id": claim.source_id,
                "lease": claim.lease_id,
                "count": len(passages),
                "content": content,
                "url": citation_url,
                "error": failure,
                "digest": checksum,
                "status": "ready" if passages else "failed",
            },
        ).one_or_none()
        if row is None:
            return False
        if not passages:
            return True
        db.execute(delete(SourcePassage).where(SourcePassage.source_id == claim.source_id))
        db.execute(
            insert(SourcePassage),
            [
                {
                    **asdict(p),
                    "source_id": claim.source_id,
                    "source_sha256": checksum,
                    "extractor": extractor,
                }
                for p in passages
            ],
        )
        db.execute(INVALIDATE, {"collection_id": row.collection_id})
        db.execute(
            INVALIDATE_ANSWERS, {"collection_id": row.collection_id, "source_id": claim.source_id}
        )
        return True


def read_document(job: Claim) -> tuple[list[str], str | None]:
    payload = job.url.encode() if job.url is not None else job.content
    child = subprocess.run(
        [sys.executable, "-m", "sourcethread.import_document", job.kind],
        input=payload,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=18,
        check=True,
    )
    result = json.loads(child.stdout)
    if "error" in result:
        raise ImportProblem(result["error"])
    return result["pages"], result.get("url")


def process_one(engine: Engine) -> bool:
    job = claim_next(engine)
    if job is None:
        return False
    if job == "exhausted":
        logger.warning("Source processing attempt limit reached")
        return True
    intact = (
        len(job.content) == job.size and hashlib.sha256(job.content).hexdigest() == job.checksum
    )
    passages: list[Passage] = []
    snapshot = None
    url = None
    error = None
    try:
        if not intact:
            raise ImportProblem("Stored file integrity check failed. Remove it and upload again.")
        if job.kind == "text":
            passages = extract(job.content, job.source_id, job.checksum)
        else:
            pages, url = read_document(job)
            if job.kind == "web":
                snapshot = pages[0].encode()
                passages = extract(
                    snapshot,
                    job.source_id,
                    hashlib.sha256(snapshot).hexdigest(),
                    extractor="web-text-v1",
                )
            else:
                for number, page in enumerate(pages, 1):
                    passages.extend(
                        extract(
                            page.encode(),
                            job.source_id,
                            job.checksum,
                            extractor=f"pdf-page-v1/{number}",
                            page_number=number,
                            ordinal_offset=len(passages),
                        )
                    )
        if not passages:
            raise ImportProblem("The source contains no searchable text.")
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        error = (
            str(exc)
            if isinstance(exc, ImportProblem)
            else "Processing failed. Check the source and retry."
        )
        passages = []
        snapshot = None
        url = None
    recorded = finish(engine, job, passages, content=snapshot, citation_url=url, failure=error)
    status = "ready" if passages else "failed"
    logger.info("Source %s: %s", job.source_id, status if recorded else "lease expired")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--once", action="store_true", help="Handle at most one eligible job, then exit"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    engine = create_engine(
        load_settings().database_url.get_secret_value(),
        connect_args=CONNECT_ARGS,
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=True,
        hide_parameters=True,
    )
    try:
        while True:
            try:
                worked = process_one(engine)
            except OperationalError:
                logger.warning("Database unavailable; pending work will be retried")
                if args.once:
                    return 1
                sleep(3)
                continue
            if args.once:
                return 0
            if not worked:
                sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
