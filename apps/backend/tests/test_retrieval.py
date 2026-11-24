"""Offline rank math and guardrails. Live relevance is inspected separately."""

import asyncio
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from sourcethread.ai.contracts import EmbeddingResult, ProviderError, Usage
from sourcethread.indexing.config import Profile
from sourcethread.indexing.lexical import LexicalIndex
from sourcethread.retrieval.contracts import Evidence, Query, RetrievalError, Snapshot
from sourcethread.retrieval.dense import ChromaSearch
from sourcethread.retrieval.ranking import fuse
from sourcethread.retrieval.service import Retriever


def test_rrf_votes_deduplication_and_ties():
    a, b, c = (UUID(int=n) for n in (1, 2, 3))
    ranked = fuse([a, a, b], [b, c])
    assert [item.id for item in ranked] == [b, a, c]
    assert ranked[0].score == pytest.approx(1 / 62 + 1 / 61)
    assert (ranked[0].dense_rank, ranked[0].lexical_rank) == (2, 1)
    assert [item.id for item in fuse([b], [a])] == [a, b]
    assert fuse([], []) == []


@pytest.mark.parametrize("question", ["   ", "!!!", "text\x00", "x" * 4001, "界" * 3000])
def test_invalid_embedding_input(question):
    with pytest.raises(ValidationError):
        Query(question=question)


@pytest.mark.parametrize(
    "case", ["success", "empty", "forbidden", "chroma", "provider", "changed", "foreign_candidate"]
)
def test_retriever_boundaries(case):
    key = uuid4()
    profile = Profile("fake-embedding", 2, "a" * 64)
    lexical = LexicalIndex.build([] if case == "empty" else [(str(key), "source information")])
    snapshot = Snapshot(uuid4(), uuid4(), uuid4(), 1, profile, lexical)
    repo, embedder, prepare, reader = AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock()
    repo.snapshot.return_value = snapshot
    prepare.return_value = reader
    reader.search.return_value = [uuid4()] if case == "foreign_candidate" else [key]
    embedder.embed.return_value = EmbeddingResult(
        catalog_id=profile.model_id,
        target="fake",
        configured_version="1",
        reported_model="fake",
        vectors=((1.0, 0.5),),
        usage=Usage(input_tokens=3),
        duration_ms=1,
    )
    repo.resolve.return_value = (
        []
        if case == "empty"
        else [
            Evidence(
                passage_id=key,
                source_id=uuid4(),
                source_sha256="c" * 64,
                filename="notes.txt",
                body="source information",
                ordinal=1,
                page_number=None,
                citation_url=None,
                start_byte=0,
                end_byte=18,
                start_line=1,
                end_line=1,
                rrf_score=2 / 61,
                dense_rank=1,
                lexical_rank=1,
            )
        ]
    )
    if case == "forbidden":
        repo.snapshot.side_effect = RetrievalError("collection_not_found")
    if case == "chroma":
        prepare.side_effect = RetrievalError("vector_index_unavailable")
    if case == "provider":
        embedder.embed.side_effect = ProviderError("timeout")
    if case == "changed":
        repo.resolve.side_effect = RetrievalError("index_changed_retry_required")
    retriever = Retriever(repo, embedder, profile, prepare)

    async def run():
        return await retriever.retrieve(
            snapshot.owner_id, snapshot.collection_id, Query(question="information")
        )

    if case in {"success", "empty"}:
        result = asyncio.run(run())
        assert len(result.items) == (0 if case == "empty" else 1)
        assert result.embedding_input_tokens == (0 if case == "empty" else 3)
    else:
        with pytest.raises(RetrievalError):
            asyncio.run(run())
    if case in {"empty", "forbidden", "chroma"}:
        embedder.embed.assert_not_awaited()
    if case in {"forbidden", "chroma", "provider", "foreign_candidate"}:
        repo.resolve.assert_not_awaited()


def test_chroma_preflight_rejects_wrong_owner_before_search():
    snapshot = Snapshot(
        uuid4(), uuid4(), uuid4(), 1, Profile("fake", 2, "a" * 64), LexicalIndex.build([])
    )
    collection = MagicMock()
    collection.metadata = {"owner_id": str(uuid4())}
    store = MagicMock()
    store.client.get_collection = AsyncMock(return_value=collection)
    with pytest.raises(RetrievalError, match="vector_index_invalid"):
        asyncio.run(ChromaSearch.prepare(store, snapshot))
    collection.query.assert_not_called()


def test_chroma_restricts_candidates_before_vector_search():
    key = uuid4()
    snapshot = Snapshot(
        uuid4(),
        uuid4(),
        uuid4(),
        1,
        Profile("fake", 2, "a" * 64),
        LexicalIndex.build([(str(key), "source")]),
    )
    collection = MagicMock()
    collection.query = AsyncMock(return_value={"ids": [[str(key)]], "distances": [[0.25]]})
    search = ChromaSearch(collection, snapshot)
    assert asyncio.run(search.search((1.0, 0.5), 20)) == [key]
    assert collection.query.call_args.kwargs["ids"] == [str(key)]
    assert collection.query.call_args.kwargs["n_results"] == 1
