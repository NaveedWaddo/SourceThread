"""Compose authorized snapshots, real query embeddings, rank fusion and citation reads."""

import asyncio
import logging
from time import perf_counter
from typing import Protocol
from uuid import UUID

from sourcethread.ai.contracts import ProviderError
from sourcethread.indexing.config import Profile
from sourcethread.indexing.vectors import ChromaStore, Vector, valid
from sourcethread.indexing.worker import Embedder
from sourcethread.retrieval.contracts import (
    Evidence,
    Query,
    RetrievalError,
    RetrievalResult,
    Snapshot,
)
from sourcethread.retrieval.dense import ChromaSearch
from sourcethread.retrieval.ranking import (
    CANDIDATES_PER_SEARCH,
    MAX_EVIDENCE,
    MAX_EVIDENCE_CHARS,
    fuse,
)
from sourcethread.retrieval.repository import EvidenceRepository

logger = logging.getLogger(__name__)


class DenseReader(Protocol):
    async def search(self, vector: Vector, limit: int) -> list[UUID]: ...


class DenseFactory(Protocol):
    async def __call__(self, snapshot: Snapshot) -> DenseReader: ...


class Retriever:
    def __init__(
        self,
        repository: EvidenceRepository,
        embedder: Embedder,
        configuration: Profile,
        prepare_dense: DenseFactory,
    ) -> None:
        self.repository = repository
        self.embedder = embedder
        self.configuration = configuration
        self.prepare_dense = prepare_dense

    async def retrieve(self, owner: UUID, collection: UUID, query: Query) -> RetrievalResult:
        started = perf_counter()
        async with asyncio.timeout(180):
            snapshot = await self.repository.snapshot(owner, collection, self.configuration)
            dense_ids: list[UUID] = []
            lexical_ids: list[UUID] = []
            input_tokens: int | None = 0
            if snapshot.lexical.documents:
                # Preflight Chroma before spending on an embedding; never silently degrade.
                dense = await self.prepare_dense(snapshot)
                try:
                    async with asyncio.timeout(125):
                        embedding = await self.embedder.embed(
                            (query.question,), model_id=self.configuration.model_id
                        )
                except ProviderError:
                    raise RetrievalError("embedding_failed") from None
                if len(embedding.vectors) != 1 or not valid(
                    embedding.vectors[0], self.configuration.dimensions
                ):
                    raise RetrievalError("embedding_invalid")
                input_tokens = embedding.usage.input_tokens
                dense_ids = await dense.search(embedding.vectors[0], CANDIDATES_PER_SEARCH)
                # Bounded corpus, but keep BM25 scoring off the worker event loop.
                lexical_hits = await asyncio.to_thread(
                    snapshot.lexical.search, query.question, CANDIDATES_PER_SEARCH
                )
                lexical_ids = [UUID(key) for key, _ in lexical_hits]
                if any(
                    str(key) not in snapshot.lexical.documents for key in dense_ids + lexical_ids
                ):
                    raise RetrievalError("index_invalid")
            ranked = fuse(dense_ids, lexical_ids)
            evidence = await self.repository.resolve(snapshot, ranked)
            selected: list[Evidence] = []
            characters = 0
            for passage in evidence:
                if len(selected) >= MAX_EVIDENCE:
                    break
                if characters + len(passage.body) <= MAX_EVIDENCE_CHARS:
                    selected.append(passage)
                    characters += len(passage.body)
            result = RetrievalResult(
                generation_id=snapshot.id,
                revision=snapshot.revision,
                embedding_model=self.configuration.model_id,
                embedding_input_tokens=input_tokens,
                duration_ms=(perf_counter() - started) * 1000,
                candidate_count=len(ranked),
                items=selected,
            )
            logger.info(
                "Retrieval generation=%s candidates=%s selected=%s "
                "input_tokens=%s duration_ms=%.0f",
                snapshot.id,
                len(ranked),
                len(selected),
                input_tokens,
                result.duration_ms,
            )
            return result


def chroma_factory(port: int) -> DenseFactory:
    async def prepare(snapshot: Snapshot) -> ChromaSearch:
        store = await ChromaStore.connect(port)
        return await ChromaSearch.prepare(store, snapshot)

    return prepare
