"""Four bounded Azure embedding requests against a disposable synthetic collection."""

import asyncio
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import create_async_engine

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.runtime import ModelRuntime
from sourcethread.ai.settings import load_model_settings
from sourcethread.core.config import ConfigurationError
from sourcethread.db.runtime import CONNECT_ARGS
from sourcethread.indexing.config import IndexSettings, profile
from sourcethread.indexing.vectors import ChromaStore
from sourcethread.indexing.worker import process_one as index_one
from sourcethread.retrieval.contracts import Query, Snapshot
from sourcethread.retrieval.dense import ChromaSearch
from sourcethread.retrieval.repository import EvidenceRepository
from sourcethread.retrieval.service import Retriever
from sourcethread.worker import process_one as ingest

SAMPLES = {
    "cache.txt": "Redis caches frequently requested product data "
    "to reduce repeated PostgreSQL reads. "
    "Cache entries expire after sixty seconds. PostgreSQL remains the authoritative store.",
    "authentication.txt": "User passwords are stored as Argon2id hashes, never plaintext. "
    "Login sessions expire and can be revoked. Each collection belongs to one account.",
    "recovery.txt": "A background worker claims a job with a lease. "
    "An expired lease can be reclaimed "
    "after a crash. A stale worker cannot publish over a newer attempt.",
}


def check_retrieval_live(client: TestClient, engine: Engine) -> None:
    settings, catalog = load_model_settings(), load_catalog()
    if not settings.azure_enabled:
        raise ConfigurationError("Configure and enable Azure before live verification")
    config = profile(catalog, settings)
    credentials = {"username": "live_" + uuid4().hex, "password": uuid4().hex}
    assert client.post("/api/v1/auth/register", json=credentials).status_code == 201
    login = client.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    headers = {"Authorization": "Bearer " + login.json()["token"]}
    owner = UUID(client.get("/api/v1/me", headers=headers).json()["id"])
    created = client.post(
        "/api/v1/collections", headers=headers, json={"name": "Synthetic live check"}
    )
    assert created.status_code == 201
    collection = UUID(created.json()["id"])
    for filename, body in SAMPLES.items():
        response = client.post(
            f"/api/v1/collections/{collection}/sources",
            content=body.encode(),
            headers=headers | {"X-Filename": filename, "Content-Type": "text/plain"},
        )
        assert response.status_code == 201 and ingest(engine)

    async def run() -> None:
        store = await ChromaStore.connect(IndexSettings().chroma_port)
        async_engine = create_async_engine(
            engine.url, connect_args=CONNECT_ARGS, hide_parameters=True
        )

        async def prepare(snapshot: Snapshot) -> ChromaSearch:
            return await ChromaSearch.prepare(store, snapshot)

        try:
            async with ModelRuntime(settings, catalog) as runtime:
                assert await index_one(engine, store, runtime, config, 10)
                retriever = Retriever(
                    EvidenceRepository(async_engine, 10), runtime, config, prepare
                )
                for label, question in (
                    ("keyword", "How are Argon2id password hashes used?"),
                    (
                        "paraphrase",
                        "How do we avoid repeatedly fetching the same products from the database?",
                    ),
                    ("unrelated", "What are the best ingredients for baking chocolate cake?"),
                ):
                    result = await retriever.retrieve(owner, collection, Query(question=question))
                    assert all(
                        hit.filename in SAMPLES and hit.body == SAMPLES[hit.filename]
                        for hit in result.items
                    )
                    ranking = ", ".join(hit.filename for hit in result.items)
                    print(
                        f"[live-retrieval] {label}: {ranking}; "
                        f"input_tokens={result.embedding_input_tokens}"
                    )
                print(
                    "[live-retrieval] Real Azure retrieval completed; "
                    "rankings are observations, not a benchmark."
                )
                print(
                    "[live-retrieval] Unrelated questions may still have nearest neighbours; "
                    "scores do not prove evidence support."
                )
        finally:
            try:
                with engine.connect() as db:
                    generations = list(db.scalars(text("SELECT id FROM app.index_generations")))
                for generation in generations:
                    await store.delete(generation)
            finally:
                await async_engine.dispose()

    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(run())
