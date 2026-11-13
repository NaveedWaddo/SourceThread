"""Run the private source ingestion worker with python -m sourcethread.worker."""

import argparse
import hashlib
import logging
from dataclasses import asdict, dataclass
from time import sleep
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import create_engine, delete, insert, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from sourcethread.core.config import load_settings
from sourcethread.db.models import SourcePassage
from sourcethread.db.runtime import CONNECT_ARGS
from sourcethread.passages import EXTRACTOR, Passage, extract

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
                UPDATE app.sources SET status='failed', lease_id=NULL, lease_until=NULL WHERE id=:id
            """),
                {"id": row.id},
            )
            return "exhausted"
        lease = uuid4()
        payload = db.execute(
            text("""
            UPDATE app.sources SET status='processing', attempts=attempts+1, lease_id=:lease,
                lease_until=clock_timestamp()+make_interval(secs => :seconds)
            WHERE id=:id RETURNING content, sha256, byte_size
        """),
            {"id": row.id, "lease": lease, "seconds": LEASE_SECONDS},
        ).one()
        return Claim(row.id, lease, payload.content, payload.sha256, payload.byte_size)


def finish(engine: Engine, claim: Claim, passages: list[Passage]) -> bool:
    # An expired worker must never overwrite a later attempt or publish late output.
    with engine.begin() as db:
        row = db.execute(
            text("""
            UPDATE app.sources SET status=:status, passage_count=:count,
                lease_id=NULL, lease_until=NULL
            WHERE id=:id AND status='processing' AND lease_id=:lease
              AND lease_until > clock_timestamp() RETURNING id
        """),
            {
                "id": claim.source_id,
                "lease": claim.lease_id,
                "count": len(passages),
                "status": "ready" if passages else "failed",
            },
        ).one_or_none()
        if row is None:
            return False
        db.execute(delete(SourcePassage).where(SourcePassage.source_id == claim.source_id))
        if passages:
            db.execute(
                insert(SourcePassage),
                [
                    {
                        **asdict(p),
                        "source_id": claim.source_id,
                        "source_sha256": claim.checksum,
                        "extractor": EXTRACTOR,
                    }
                    for p in passages
                ],
            )
        return True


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
    try:
        passages = extract(job.content, job.source_id, job.checksum) if intact else []
    except UnicodeDecodeError:
        passages = []
    recorded = finish(engine, job, passages)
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
