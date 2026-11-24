"""Focused disposable-DB/Chroma contract checks with synthetic embeddings only."""

import asyncio
from unittest.mock import patch
from uuid import UUID

from check_retrieval import check_retrieval
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine, RowMapping

from sourcethread.ai.contracts import EmbeddingResult, ProviderError, Usage
from sourcethread.indexing import jobs
from sourcethread.indexing.config import IndexSettings, Profile
from sourcethread.indexing.lexical import LexicalIndex
from sourcethread.indexing.vectors import ChromaStore
from sourcethread.indexing.worker import cleanup, process_one
from sourcethread.worker import process_one as ingest


class SyntheticEmbeddings:
    def __init__(self) -> None:
        self.count = 0
        self.fail = False

    async def embed(
        self, texts: tuple[str, ...], *, model_id: str | None = None
    ) -> EmbeddingResult:
        if self.fail:
            raise ProviderError("synthetic_failure")
        self.count += len(texts)
        return EmbeddingResult(
            catalog_id="synthetic",
            target="synthetic",
            configured_version="1",
            reported_model="synthetic",
            vectors=tuple((1.0, float(len(t))) for t in texts),
            usage=Usage(input_tokens=len(texts)),
            duration_ms=0,
        )


def check_indexing(client: TestClient, engine: Engine) -> None:
    from uuid import uuid4

    def login() -> dict[str, str]:
        credentials = {"username": uuid4().hex, "password": uuid4().hex}
        assert client.post("/api/v1/auth/register", json=credentials).status_code == 201
        return {
            "Authorization": "Bearer "
            + client.post("/api/v1/auth/login", json=credentials).json()["token"]
        }

    owner, other = login(), login()
    created = client.post("/api/v1/collections", headers=owner, json={"name": "Index contract"})
    assert created.status_code == 201
    key = UUID(created.json()["id"])
    root = f"/api/v1/collections/{key}"
    assert client.get(root + "/index", headers=owner).json()["status"] == "not_indexed"
    assert client.get(root + "/index", headers=other).status_code == 404
    assert client.get(root + "/index").status_code == 401

    def upload(filename: str, body: bytes) -> str:
        response = client.post(
            root + "/sources",
            headers=owner | {"X-Filename": filename, "Content-Type": "text/plain"},
            content=body,
        )
        assert response.status_code == 201
        assert ingest(engine)
        return str(response.json()["id"])

    def state() -> RowMapping:
        with engine.connect() as db:
            return (
                db.execute(
                    text("SELECT * FROM app.collection_indexes WHERE collection_id=:id"),
                    {"id": key},
                )
                .mappings()
                .one()
            )

    first_source = upload("first.txt", b"alpha evidence")
    assert state()["status"] == "queued"
    config = Profile("synthetic", 2, "a" * 64)
    first = jobs.claim(engine, config, 100)
    assert isinstance(first, jobs.Job)
    assert jobs.claim(engine, config, 100) is None
    with engine.begin() as db:
        db.execute(
            text("UPDATE app.collection_indexes SET lease_until=now() WHERE collection_id=:id"),
            {"id": key},
        )
    replacement = jobs.claim(engine, config, 100)
    assert isinstance(replacement, jobs.Job) and replacement.id != first.id
    assert not jobs.renew(engine, first)
    assert not jobs.finish(engine, first, LexicalIndex.build([]))
    jobs.finish(engine, replacement, None, failure="Synthetic interrupted attempt")
    assert state()["status"] == "failed"
    assert jobs.enqueue(engine, config, key) == 1
    assert jobs.enqueue(engine, config, key) == 0

    async def verify() -> None:
        store = await ChromaStore.connect(IndexSettings().chroma_port)
        fake = SyntheticEmbeddings()
        try:
            assert await process_one(engine, store, fake, config, 100)
            assert state()["status"] == "ready" and fake.count == 1
            active = state()["active_generation"]
            assert await store.count(active) == 1
            assert jobs.enqueue(engine, config, key) == 0
            with engine.connect() as db:
                lexical = db.scalar(
                    text("SELECT lexical FROM app.index_generations WHERE id=:id"), {"id": active}
                )
            assert LexicalIndex.model_validate(lexical).search("alpha")[0][0] == str(
                first.documents[0].id
            )
            assert client.get(root + "/index", headers=owner).json()["passage_count"] == 1

            upload("second.txt", b"beta evidence")
            assert state()["status"] == "queued" and state()["active_generation"] == active
            assert await process_one(engine, store, fake, config, 100)
            assert fake.count == 2  # The unchanged first passage reused its existing vector.
            assert await store.count(state()["active_generation"]) == 2
            await check_retrieval(engine, store, SyntheticEmbeddings(), config, key)

            upload("third.txt", b"gamma evidence")
            active = state()["active_generation"]
            fake.fail = True
            assert await process_one(engine, store, fake, config, 100)
            assert state()["status"] == "failed" and state()["active_generation"] == active
            assert jobs.enqueue(engine, config, key) == 1
            fake.fail = False
            assert await process_one(engine, store, fake, config, 100)
            assert state()["status"] == "ready" and fake.count == 3

            # Web refresh replaces passage identity and invalidates its previous snapshot.
            url = "https://example.org/index-check"
            web = client.post(root + "/sources/web", headers=owner, json={"url": url})
            assert web.status_code == 201
            with patch(
                "sourcethread.worker.read_document", return_value=(["old web evidence"], url)
            ):
                assert ingest(engine)
            assert await process_one(engine, store, fake, config, 100)
            web_path = root + "/sources/" + web.json()["id"]
            assert client.post(web_path + "/refresh", headers=owner).status_code == 200
            with patch(
                "sourcethread.worker.read_document", return_value=(["new web evidence"], url)
            ):
                assert ingest(engine)
            assert await process_one(engine, store, fake, config, 100)
            assert fake.count == 5

            # Deleting during a build clears lexical data immediately and fences publication.
            assert jobs.enqueue(engine, config, key, rebuild=True) == 1
            stale = jobs.claim(engine, config, 100)
            assert isinstance(stale, jobs.Job)
            await store.create(stale)
            assert (
                client.delete(root + "/sources/" + first_source, headers=other).status_code == 404
            )
            assert (
                client.delete(root + "/sources/" + first_source, headers=owner).status_code == 204
            )
            assert not jobs.renew(engine, stale)
            assert not jobs.finish(engine, stale, LexicalIndex.build([]))
            assert state()["active_generation"] is None
            with engine.connect() as db:
                assert (
                    db.scalar(
                        text("SELECT count(*) FROM app.index_generations WHERE lexical IS NOT NULL")
                    )
                    == 0
                )
            await cleanup(engine, store)
            await cleanup(engine, store)  # Idempotent tombstones also cover late writes.
            assert await process_one(engine, store, fake, config, 100)
            assert await store.count(state()["active_generation"]) == 3

            changed = Profile("new-synthetic", 2, "b" * 64)
            assert jobs.enqueue(engine, changed, key) == 1
            incompatible = jobs.claim(engine, changed, 100)
            assert isinstance(incompatible, jobs.Job) and incompatible.previous is None
            jobs.finish(engine, incompatible, None, failure="Synthetic failure")
            assert jobs.enqueue(engine, changed, key) == 1
            assert jobs.claim(engine, changed, 1) == "failed"
            assert state()["status"] == "failed"
        finally:
            # Only collections recorded in this invocation's disposable DB are removed.
            with engine.connect() as db:
                generations = list(db.scalars(text("SELECT id FROM app.index_generations")))
            for generation in generations:
                await store.delete(generation)

    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(verify())
