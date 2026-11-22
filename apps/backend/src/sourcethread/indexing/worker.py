"""Build derived indexes; imports and question admission never invoke this worker."""

import asyncio
import logging
from time import monotonic
from typing import Protocol

from sqlalchemy.engine import Engine

from sourcethread.ai.contracts import EmbeddingResult, ProviderError
from sourcethread.indexing import jobs
from sourcethread.indexing.config import Profile
from sourcethread.indexing.lexical import LexicalIndex
from sourcethread.indexing.vectors import VectorStore, valid

logger = logging.getLogger(__name__)
BATCH_SIZE = 32
# Byte-level BPE cannot produce more tokens than input UTF-8 bytes. Current passages
# are <=1200 characters; this conservative cap also bounds each batch to <=256K tokens.
MAX_INPUT_BYTES = 8000


class Embedder(Protocol):
    async def embed(
        self, texts: tuple[str, ...], *, model_id: str | None = None
    ) -> EmbeddingResult: ...


async def process_one(
    engine: Engine,
    store: VectorStore,
    embedder: Embedder,
    configuration: Profile,
    max_passages: int,
) -> bool:
    job = jobs.claim(engine, configuration, max_passages)
    if job is None:
        return False
    if job == "failed":
        logger.warning("Index claim rejected: attempt or passage limit")
        return True
    started = monotonic()
    embedded = reused = tokens = 0
    usage_known = True
    try:
        # Validate the ENTIRE snapshot before making any paid request. Never truncate citations.
        if any(not p.body.strip() or len(p.body.encode()) > MAX_INPUT_BYTES for p in job.documents):
            raise ValueError("Embedding passage limit exceeded")
        lexical = LexicalIndex.build((str(p.id), p.body) for p in job.documents)
        await store.create(job)
        for start in range(0, len(job.documents), BATCH_SIZE):
            if not jobs.renew(engine, job):
                return True
            batch = job.documents[start : start + BATCH_SIZE]
            cached = await store.reuse(job, batch)
            missing = tuple(p for p in batch if p.id not in cached)
            if missing:
                if not jobs.renew(engine, job):
                    return True
                async with asyncio.timeout(125):
                    result = await embedder.embed(
                        tuple(p.body for p in missing), model_id=configuration.model_id
                    )
                if len(result.vectors) != len(missing) or any(
                    not valid(v, configuration.dimensions) for v in result.vectors
                ):
                    raise ValueError("Invalid embedding response")
                cached.update(
                    {p.id: vector for p, vector in zip(missing, result.vectors, strict=True)}
                )
                embedded += len(missing)
                tokens += result.usage.input_tokens or 0
                usage_known = usage_known and result.usage.input_tokens is not None
            reused += len(batch) - len(missing)
            if not jobs.renew(engine, job):
                return True
            await store.write(job, batch, tuple(cached[p.id] for p in batch))
        if not jobs.renew(engine, job):
            return True
        if await store.count(job.id) != len(job.documents):
            raise ValueError("Incomplete vector snapshot")
        published = jobs.finish(engine, job, lexical)
        logger.info(
            "Index %s: published=%s embedded=%s reused=%s input_tokens=%s duration_ms=%.0f",
            job.id,
            published,
            embedded,
            reused,
            tokens if usage_known else "unknown",
            (monotonic() - started) * 1000,
        )
    except Exception as error:
        # SDK/database exceptions may contain source text or credentials. Never log raw exceptions.
        failure = (
            f"Embedding provider failed ({error.code}); retry explicitly."
            if isinstance(error, ProviderError)
            else "Indexing failed; check model access, Chroma, and passage limits, then retry."
        )
        jobs.finish(engine, job, None, failure=failure)
        logger.warning("Index %s failed (%s)", job.id, type(error).__name__)
    return True


async def cleanup(engine: Engine, store: VectorStore) -> int:
    removed = 0
    for generation in jobs.garbage(engine):
        await store.delete(generation)
        jobs.cleaned(engine, generation)
        removed += 1
    return removed
