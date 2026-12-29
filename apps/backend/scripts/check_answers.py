"""Focused answer execution checks in check_database's disposable database."""

import asyncio
import json
from unittest.mock import patch
from uuid import UUID, uuid4

from check_indexing import SyntheticEmbeddings
from check_investigation_journal import check_investigation_journal
from check_memory import check_memory
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import create_async_engine

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.contracts import GenerationRequest, GenerationResult, ProviderError, Usage
from sourcethread.ai.runtime import ModelRuntime
from sourcethread.ai.settings import load_model_settings
from sourcethread.answers import jobs
from sourcethread.answers.__main__ import process_one
from sourcethread.answers.checkpoints import checkpoints
from sourcethread.answers.failures import failure_message
from sourcethread.answers.workflow import execute
from sourcethread.db.runtime import CONNECT_ARGS
from sourcethread.indexing.config import IndexSettings, Profile, profile
from sourcethread.indexing.vectors import ChromaStore
from sourcethread.indexing.worker import process_one as index_one
from sourcethread.retrieval.contracts import Snapshot
from sourcethread.retrieval.dense import ChromaSearch
from sourcethread.retrieval.repository import EvidenceRepository
from sourcethread.retrieval.service import Retriever
from sourcethread.worker import process_one as ingest

DOCUMENT = "Cache entries expire after sixty seconds. PostgreSQL is the authoritative store."


class SyntheticGeneration:
    def __init__(self) -> None:
        self.calls = 0
        self.expected_model_id = "azure-gpt-54-mini"
        self.output = (
            '{"outcome":"answered","parts":[{"text":"Sixty seconds.","citations":["S1"]}]}'
        )

    async def generate(
        self, request: GenerationRequest, *, model_id: str | None = None
    ) -> GenerationResult:
        self.calls += 1
        assert DOCUMENT in request.messages[0].text
        assert model_id == self.expected_model_id
        assert (
            request.max_output_tokens
            <= load_catalog().select(model_id, "generation").max_output_tokens
        )
        return self.result()

    def result(self) -> GenerationResult:
        model = load_catalog().select(self.expected_model_id, "generation")
        return GenerationResult(
            catalog_id=model.id,
            provider=model.provider,
            target=model.target,
            configured_version=model.version,
            text=self.output,
            outcome="completed",
            usage=Usage(input_tokens=10, output_tokens=10),
            duration_ms=0,
        )


def check_answers(
    client: TestClient, engine: Engine, *, live: bool, followups: bool = False
) -> None:
    def account() -> dict[str, str]:
        credentials = {"username": uuid4().hex, "password": uuid4().hex}
        assert client.post("/api/v1/auth/register", json=credentials).status_code == 201
        login = client.post("/api/v1/auth/login", json=credentials)
        assert login.status_code == 200
        return {"Authorization": "Bearer " + login.json()["token"]}

    owner, other = account(), account()
    created = client.post("/api/v1/collections", headers=owner, json={"name": "Answer check"})
    assert created.status_code == 201
    collection = UUID(created.json()["id"])
    root = f"/api/v1/collections/{collection}"
    url = "https://example.org/answer-check"
    source = client.post(root + "/sources/web", headers=owner, json={"url": url})
    assert source.status_code == 201
    source_path = root + "/sources/" + source.json()["id"]
    with patch("sourcethread.worker.read_document", return_value=([DOCUMENT], url)):
        assert ingest(engine)

    def submit(
        question: str = "When do cache entries expire?",
        conversation_id: str | None = None,
        model_id: str | None = None,
    ) -> str:
        key = str(uuid4())
        response = client.post(
            root + "/questions",
            headers=owner | {"Idempotency-Key": key},
            json={"question": question, "conversation_id": conversation_id, "model_id": model_id},
        )
        assert response.status_code == 201
        run = response.json()["run"]
        assert run["status"] == "queued"
        replay = client.post(
            root + "/questions",
            headers=owner | {"Idempotency-Key": key},
            json={"question": question, "conversation_id": conversation_id, "model_id": model_id},
        )
        assert replay.status_code == 200 and replay.json()["run"]["id"] == run["id"]
        return str(run["id"])

    def read(run_id: str) -> dict[str, object]:
        response = client.get(root + "/questions/" + run_id, headers=owner)
        assert response.status_code == 200
        value: dict[str, object] = response.json()
        return value

    async def run() -> None:
        store = await ChromaStore.connect(IndexSettings().chroma_port)
        async_engine = create_async_engine(
            engine.url, connect_args=CONNECT_ARGS, hide_parameters=True
        )
        catalog, settings = load_catalog(), load_model_settings()
        config = profile(catalog, settings) if live else Profile("synthetic", 2, "a" * 64)
        fake = SyntheticGeneration()

        async def prepare(snapshot: Snapshot) -> ChromaSearch:
            return await ChromaSearch.prepare(store, snapshot)

        try:
            async with (
                ModelRuntime(settings, catalog) as runtime,
                checkpoints(engine.url.render_as_string(hide_password=False), setup=True) as saver,
            ):
                embeddings = runtime if live else SyntheticEmbeddings()
                generator = runtime if live else fake
                assert await index_one(engine, store, embeddings, config, 10)
                retriever = Retriever(
                    EvidenceRepository(async_engine, 10), embeddings, config, prepare
                )
                if not live:
                    await check_memory(
                        client, engine, async_engine, retriever, saver, root, owner, other
                    )
                    await check_investigation_journal(
                        client,
                        engine,
                        async_engine,
                        retriever,
                        saver,
                        root,
                        owner,
                        UUID(source.json()["id"]),
                    )
                first = submit()
                assert await process_one(async_engine, retriever, generator, saver)
                result = read(first)
                assert result["status"] == "completed", result.get("failure")
                assert (
                    isinstance(result["answer"], dict) and result["answer"]["outcome"] == "answered"
                )
                citations = result["citations"]
                assert isinstance(citations, list) and citations[0]["body"] == DOCUMENT
                assert client.get(root + "/questions/" + first, headers=other).status_code == 404
                assert not await process_one(async_engine, retriever, generator, saver)
                if live:
                    print("[live-answers] Grounded answer: " + json.dumps(result["answer"]))
                    print("[live-answers] Usage: " + json.dumps(result["usage"]))
                    if followups:
                        followup = submit(
                            "What remains authoritative after they expire?",
                            str(result["conversation_id"]),
                        )
                        with engine.connect() as db:
                            execution = db.scalar(
                                text("SELECT execution FROM app.question_runs WHERE id=:id"),
                                {"id": UUID(followup)},
                            )
                        assert execution["context_run_ids"] == [first]
                        assert await process_one(async_engine, retriever, generator, saver)
                        answer = read(followup)["answer"]
                        assert isinstance(answer, dict) and answer["outcome"] == "answered"
                        print("[live-conversations] Follow-up answer: " + json.dumps(answer))
                        return
                    unrelated = submit("What is the capital city of France?")
                    assert await process_one(async_engine, retriever, generator, saver)
                    answer = read(unrelated)["answer"]
                    assert isinstance(answer, dict) and answer["outcome"] == "insufficient_evidence"
                    print("[live-answers] Unrelated question returned insufficient evidence.")
                    return

                # Read-only SSE reconnects return the saved answer without model work/quota.
                events = root + "/questions/" + first + "/events"
                assert client.get(events, headers=other).status_code == 404
                assert client.get(events).status_code == 401
                allowance_before = client.get("/api/v1/me/question-allowance", headers=owner).json()
                for _ in range(2):
                    stream = client.get(events, headers=owner)
                    assert stream.status_code == 200
                    assert stream.headers["content-type"].startswith("text/event-stream")
                    assert '"status":"completed"' in stream.text and DOCUMENT in stream.text
                assert (
                    client.get("/api/v1/me/question-allowance", headers=owner).json()
                    == allowance_before
                )
                assert fake.calls == 1
                # Completion won the race: Stop cannot retract an already published answer.
                assert (
                    client.post(root + "/questions/" + first + "/cancel", headers=owner).json()[
                        "status"
                    ]
                    == "completed"
                )

                queued = submit()
                cancel_url = root + "/questions/" + queued + "/cancel"
                assert client.post(cancel_url, headers=other).status_code == 404
                allowance_before = client.get("/api/v1/me/question-allowance", headers=owner).json()
                for _ in range(2):
                    assert client.post(cancel_url, headers=owner).json()["status"] == "cancelled"
                with engine.connect() as db:
                    key = db.scalar(
                        text("SELECT idempotency_key FROM app.question_runs WHERE id=:id"),
                        {"id": UUID(queued)},
                    )
                replay = client.post(
                    root + "/questions",
                    headers=owner | {"Idempotency-Key": str(key)},
                    json={"question": "When do cache entries expire?"},
                )
                assert replay.status_code == 200 and replay.json()["run"]["status"] == "cancelled"
                assert (
                    client.get("/api/v1/me/question-allowance", headers=owner).json()
                    == allowance_before
                )
                assert not await process_one(async_engine, retriever, fake, saver)
                assert fake.calls == 1

                # Successful refresh invalidates a saved answer, even before reindexing.
                assert client.post(source_path + "/refresh", headers=owner).status_code == 200
                with patch("sourcethread.worker.read_document", return_value=([DOCUMENT], url)):
                    assert ingest(engine)
                assert read(first)["status"] == "failed" and read(first)["answer"] is None
                assert await index_one(engine, store, embeddings, config, 10)

                interrupted = submit()
                job = await jobs.claim(async_engine)
                assert job is not None and str(job.id) == interrupted
                assert await jobs.claim(async_engine) is None
                job.execution.generation_started = True
                await jobs.save(async_engine, job, "generating")
                with engine.begin() as db:
                    db.execute(
                        text("UPDATE app.question_runs SET lease_until=now() WHERE id=:id"),
                        {"id": job.id},
                    )
                assert await jobs.claim(async_engine) is None
                assert read(interrupted)["status"] == "failed" and fake.calls == 1
                try:
                    await jobs.save(async_engine, job, "generating")
                    raise AssertionError("Stale lease published")
                except jobs.LostLease:
                    pass

                recovered = submit()
                job = await jobs.claim(async_engine)
                assert job is not None and str(job.id) == recovered
                # Simulate process loss after the result journal commits but before publication.
                original = jobs.save

                async def crash_after_result(
                    engine_arg: object, saved: jobs.Job, phase: str
                ) -> None:
                    await original(async_engine, saved, phase)
                    if phase == "validating":
                        raise RuntimeError("simulated process loss")

                with patch(
                    "sourcethread.answers.workflow.jobs.save", side_effect=crash_after_result
                ):
                    try:
                        await execute(async_engine, job, retriever, fake, saver)
                        raise AssertionError("Expected interruption")
                    except ValueError:
                        pass
                calls = fake.calls
                with engine.begin() as db:
                    db.execute(
                        text("UPDATE app.question_runs SET lease_until=now() WHERE id=:id"),
                        {"id": job.id},
                    )
                assert await process_one(async_engine, retriever, fake, saver)
                assert read(recovered)["status"] == "completed" and fake.calls == calls

                # Before generation starts, a new lease can safely finish the question.
                early = submit()
                job = await jobs.claim(async_engine)
                assert job is not None and str(job.id) == early
                with engine.begin() as db:
                    db.execute(
                        text("UPDATE app.question_runs SET lease_until=now() WHERE id=:id"),
                        {"id": job.id},
                    )
                assert await process_one(async_engine, retriever, fake, saver)
                assert read(early)["status"] == "completed" and fake.calls == calls + 1
                # Late failure from the previous lease must not overwrite the answer.
                await jobs.fail(async_engine, job, "stale failure")
                assert read(early)["status"] == "completed"

                cancelled_in_generation = submit()
                started, stopped = asyncio.Event(), asyncio.Event()

                async def blocking_generation(
                    request: GenerationRequest, *, model_id: str | None = None
                ) -> GenerationResult:
                    started.set()
                    try:
                        await asyncio.Future[None]()
                    finally:
                        stopped.set()
                    raise AssertionError("Unreachable")

                with patch.object(fake, "generate", side_effect=blocking_generation):
                    worker = asyncio.create_task(process_one(async_engine, retriever, fake, saver))
                    try:
                        await asyncio.wait_for(started.wait(), 10)
                        cancelled = client.post(
                            root + "/questions/" + cancelled_in_generation + "/cancel",
                            headers=owner,
                        )
                        assert (
                            cancelled.status_code == 200
                            and cancelled.json()["status"] == "cancelled"
                        )
                        assert await asyncio.wait_for(worker, 5)
                        assert stopped.is_set()
                    finally:
                        worker.cancel()
                        await asyncio.gather(worker, return_exceptions=True)
                assert read(cancelled_in_generation)["answer"] is None

                # Cancellation after journaling a result still fences final publication.
                cancelled_before_publish = submit()

                async def stop_after_result(
                    engine_arg: object, saved: jobs.Job, phase: str
                ) -> None:
                    await original(async_engine, saved, phase)
                    if phase == "validating":
                        response = client.post(
                            root + "/questions/" + str(saved.id) + "/cancel", headers=owner
                        )
                        assert response.json()["status"] == "cancelled"

                with patch(
                    "sourcethread.answers.workflow.jobs.save", side_effect=stop_after_result
                ):
                    assert await process_one(async_engine, retriever, fake, saver)
                assert read(cancelled_before_publish)["status"] == "cancelled"
                assert read(cancelled_before_publish)["answer"] is None

                for model_id in ["azure-gpt-54-nano", "bedrock-nova-micro", "bedrock-nova-lite"]:
                    fake.expected_model_id = model_id
                    selected = submit(
                        conversation_id=str(read(first)["conversation_id"]), model_id=model_id
                    )
                    assert await process_one(async_engine, retriever, fake, saver)
                    result = read(selected)
                    assert result["status"] == "completed" and result["model_id"] == model_id
                    assert result["generated"] is True
                    assert result["provider"] == (
                        "bedrock" if model_id.startswith("bedrock") else "azure_openai"
                    )
                fake.expected_model_id = "azure-gpt-54-mini"

                mismatched = submit()
                wrong_result = fake.result().model_copy(update={"catalog_id": "bedrock-nova-lite"})
                with patch.object(fake, "generate", return_value=wrong_result):
                    assert await process_one(async_engine, retriever, fake, saver)
                assert read(mismatched)["status"] == "failed" and read(mismatched)["answer"] is None

                for error in [
                    ProviderError("authentication"),
                    ProviderError("rate_limited"),
                    ProviderError("timeout", outcome_unknown=True),
                    TimeoutError(),
                ]:
                    failed = submit()
                    with patch.object(fake, "generate", side_effect=error) as generate:
                        assert await process_one(async_engine, retriever, fake, saver)
                        result = read(failed)
                        assert result["status"] == "failed" and result["answer"] is None
                        assert result["failure"] == failure_message(error)
                        assert not await process_one(async_engine, retriever, fake, saver)
                        assert generate.call_count == 1

                bad = submit()
                fake.output = (
                    '{"outcome":"answered","parts":'
                    '[{"text":"private invalid output","citations":["S99"]}]}'
                )
                assert await process_one(async_engine, retriever, fake, saver)
                assert read(bad)["status"] == "failed" and read(bad)["answer"] is None
                assert "citation or format checks" in str(read(bad)["failure"])
                # Checkpoint payloads contain only IDs/stages and safe errors, no private text.
                async for checkpoint in saver.alist(None):
                    serialized = repr(checkpoint)
                    assert DOCUMENT not in serialized and "private invalid output" not in serialized
                fake.output = SyntheticGeneration().output
                original_generate = fake.generate

                refreshed_during_generation = submit()

                async def refresh_during_generation(
                    request: GenerationRequest, *, model_id: str | None = None
                ) -> GenerationResult:
                    result = await original_generate(request, model_id=model_id)
                    assert client.post(source_path + "/refresh", headers=owner).status_code == 200
                    with patch("sourcethread.worker.read_document", return_value=([DOCUMENT], url)):
                        assert ingest(engine)
                    return result

                with patch.object(fake, "generate", side_effect=refresh_during_generation):
                    assert await process_one(async_engine, retriever, fake, saver)
                result = read(refreshed_during_generation)
                assert result["status"] == "failed" and result["answer"] is None
                assert await index_one(engine, store, embeddings, config, 10)
                deleted_during_generation = submit()

                async def delete_during_generation(
                    request: GenerationRequest, *, model_id: str | None = None
                ) -> GenerationResult:
                    result = await original_generate(request, model_id=model_id)
                    assert client.delete(source_path, headers=owner).status_code == 204
                    return result

                with patch.object(fake, "generate", side_effect=delete_during_generation):
                    assert await process_one(async_engine, retriever, fake, saver)
                assert read(deleted_during_generation)["status"] == "failed"
                assert read(deleted_during_generation)["answer"] is None
                assert read(recovered)["answer"] is None and read(recovered)["status"] == "failed"
                # Source invalidation must not change a user's terminal cancelled state.
                assert read(cancelled_in_generation)["status"] == "cancelled"
                assert read(cancelled_before_publish)["status"] == "cancelled"
                with engine.connect() as db:
                    assert (
                        db.scalar(
                            text(
                                "SELECT count(*) FROM app.question_runs WHERE execution ? 'result'"
                            )
                        )
                        == 0
                    )
                print(
                    "[answers] Ownership, replay, checkpoints, refresh/delete, "
                    "invalid citations, model failures/timeouts, SSE, cancellation, "
                    "leases and recovery passed."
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
