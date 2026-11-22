"""Offline index math and failure boundaries; never connect to a provider or database."""

import asyncio
import math
from dataclasses import replace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.contracts import EmbeddingResult, ProviderError, Usage
from sourcethread.ai.settings import ModelSettings
from sourcethread.indexing.config import Profile, profile
from sourcethread.indexing.jobs import Document, Job, manifest
from sourcethread.indexing.lexical import LexicalIndex
from sourcethread.indexing.vectors import valid
from sourcethread.indexing.worker import process_one


def test_bm25_roundtrip_and_ranking():
    index = LexicalIndex.build([("a", "alpha beta"), ("b", "alpha alpha"), ("c", "gamma")])
    recovered = LexicalIndex.model_validate_json(index.model_dump_json())
    assert recovered.search("BETA") == [
        (
            "a",
            pytest.approx(math.log(1 + 2.5 / 1.5) * 2.2 / (1 + 1.2 * (0.25 + 0.75 * 2 / (5 / 3)))),
        )
    ]
    assert recovered.search("alpha")[0][0] == "b"
    assert recovered.search("missing") == []
    assert recovered.search("alpha alpha") == recovered.search("alpha")
    assert LexicalIndex.build([]).search("alpha") == []
    assert LexicalIndex.build([("x", "!!!")]).search("alpha") == []
    with pytest.raises(ValueError):
        recovered.model_copy(update={"format": "future"}).search("alpha")


def test_profile_tracks_embedding_space_not_credentials():
    catalog = load_catalog()
    settings = ModelSettings(
        _env_file=None, azure_base_url="https://example.openai.azure.com/openai/v1/"
    )
    baseline = profile(catalog, settings)
    changed_key = settings.model_copy(update={"azure_api_key": "ignored-in-identity"})
    assert profile(catalog, changed_key) == baseline
    changed_host = settings.model_copy(
        update={"azure_base_url": "https://other.openai.azure.com/openai/v1/"}
    )
    assert profile(catalog, changed_host).fingerprint != baseline.fingerprint
    embedding = catalog.select(catalog.default_embedding, "embedding")
    for changed in ({"version": "next"}, {"dimensions": 256}, {"target": "new-deployment"}):
        updated = catalog.model_copy(
            update={
                "models": tuple(
                    entry.model_copy(update=changed) if entry == embedding else entry
                    for entry in catalog.models
                )
            }
        )
        assert profile(updated, settings).fingerprint != baseline.fingerprint


@pytest.mark.parametrize("vector", [(0.0, 0.0), (math.nan, 1.0), (math.inf, 1.0), (1.0,)])
def test_reject_invalid_vectors(vector):
    assert not valid(vector, 2)


@pytest.mark.parametrize(
    "case", ["success", "reuse", "oversized", "provider", "invalid", "partial", "stale"]
)
def test_worker_publication_boundary(case):
    doc = Document(uuid4(), uuid4(), "a" * 64, "hello")
    if case == "oversized":
        doc = replace(doc, body="x" * 8001)
    config = Profile("synthetic", 2, "b" * 64)
    job = Job(uuid4(), uuid4(), uuid4(), 1, config, (doc,), manifest((doc,)), None)
    store, embedder, engine = AsyncMock(), AsyncMock(), MagicMock()
    store.reuse.return_value = {doc.id: (1.0, 0.5)} if case == "reuse" else {}
    store.count.return_value = 0 if case == "partial" else 1
    result = EmbeddingResult(
        catalog_id="synthetic",
        target="fake",
        configured_version="1",
        reported_model="fake",
        vectors=((1.0, 0.5),),
        usage=Usage(input_tokens=1),
        duration_ms=0,
    )
    embedder.embed.return_value = result
    if case == "invalid":
        embedder.embed.return_value = result.model_copy(update={"vectors": ((1.0,),)})
    if case == "provider":
        embedder.embed.side_effect = ProviderError("timeout", outcome_unknown=True)
    with (
        patch("sourcethread.indexing.jobs.claim", return_value=job),
        patch("sourcethread.indexing.jobs.renew", return_value=case != "stale"),
        patch("sourcethread.indexing.jobs.finish", return_value=True) as finish,
    ):
        assert asyncio.run(process_one(engine, store, embedder, config, 100))
    if case == "stale":
        finish.assert_not_called()
        embedder.embed.assert_not_called()
    elif case in {"success", "reuse"}:
        assert isinstance(finish.call_args.args[2], LexicalIndex)
        store.write.assert_awaited_once()
        if case == "reuse":
            embedder.embed.assert_not_called()
    else:
        assert finish.call_args.args[2] is None
        assert "failure" in finish.call_args.kwargs
        if case == "oversized":
            embedder.embed.assert_not_called()
            store.create.assert_not_called()
