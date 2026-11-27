"""Conversation ownership, pagination, admission and fresh context in a disposable DB."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import create_async_engine

from sourcethread.answers.context import recent_context
from sourcethread.answers.jobs import Execution, Job
from sourcethread.db.runtime import CONNECT_ARGS
from sourcethread.worker import process_one as ingest


def check_conversations(client: TestClient, engine: Engine) -> None:
    def account() -> dict[str, str]:
        body = {"username": uuid4().hex, "password": uuid4().hex}
        assert client.post("/api/v1/auth/register", json=body).status_code == 201
        return {
            "Authorization": "Bearer "
            + client.post("/api/v1/auth/login", json=body).json()["token"]
        }

    owner, other = account(), account()
    collection = client.post("/api/v1/collections", headers=owner, json={"name": "History"}).json()[
        "id"
    ]
    wrong_collection = client.post(
        "/api/v1/collections", headers=owner, json={"name": "Separate"}
    ).json()["id"]
    root = f"/api/v1/collections/{collection}"
    path = root + "/questions"
    payload = {"question": "When do Redis cache entries expire?"}
    headers = owner | {"Idempotency-Key": str(uuid4())}
    first = client.post(path, headers=headers, json=payload)
    assert first.status_code == 201
    run = first.json()["run"]
    conversation = run["conversation_id"]
    history_path = root + f"/conversations/{conversation}/questions"
    assert client.post(path, headers=headers, json=payload).json()["run"]["id"] == run["id"]
    assert len(client.get(root + "/conversations", headers=owner).json()["items"]) == 1
    assert client.get(root + "/conversations", headers=other).status_code == 404
    assert client.get(history_path, headers=other).status_code == 404
    assert client.get(history_path).status_code == 401
    assert (
        client.get(
            f"/api/v1/collections/{wrong_collection}/conversations/{conversation}/questions",
            headers=owner,
        ).status_code
        == 404
    )
    followup = {"question": "How long do they last?", "conversation_id": conversation}
    assert (
        client.post(
            path, headers=owner | {"Idempotency-Key": str(uuid4())}, json=followup
        ).status_code
        == 409
    )
    assert client.get("/api/v1/me/question-allowance", headers=owner).json()["used"] == 1

    uploaded = client.post(
        root + "/sources",
        headers=owner | {"X-Filename": "cache.txt", "Content-Type": "text/plain"},
        content=b"Redis cache entries expire after sixty seconds.",
    )
    assert uploaded.status_code == 201 and ingest(engine)
    source_id = uploaded.json()["id"]
    with engine.begin() as db:
        passage = db.execute(
            text("SELECT * FROM app.passages WHERE source_id=:id"), {"id": UUID(source_id)}
        ).one()
        row = db.execute(
            text("SELECT * FROM app.question_runs WHERE id=:id"), {"id": UUID(run["id"])}
        ).one()
        execution = Execution.model_validate(row.execution).model_dump(mode="json")
        execution["references"] = [
            {
                "passage_id": str(passage.id),
                "source_id": source_id,
                "source_sha256": passage.source_sha256,
            }
        ]
        db.execute(
            text("""UPDATE app.question_runs SET status='completed', phase='complete',
            answer=CAST(:answer AS jsonb), execution=CAST(:execution AS jsonb) WHERE id=:id"""),
            {
                "id": row.id,
                "answer": json.dumps(
                    {
                        "outcome": "answered",
                        "parts": [{"text": "Sixty seconds", "citations": ["S1"]}],
                    }
                ),
                "execution": json.dumps(execution),
            },
        )

    another = client.post(
        path, headers=owner | {"Idempotency-Key": str(uuid4())}, json={"question": "Separate topic"}
    )
    assert another.status_code == 201
    alien = another.json()["run"]
    with engine.begin() as db:
        db.execute(
            text("""UPDATE app.question_runs q SET status='completed', phase='complete',
            answer=original.answer, execution=original.execution FROM app.question_runs original
            WHERE q.id=:alien AND original.id=:original"""),
            {"alien": UUID(alien["id"]), "original": UUID(run["id"])},
        )
    barrier = Barrier(2)

    def send(_: int) -> tuple[int, dict[str, object]]:
        barrier.wait(timeout=10)
        response = client.post(
            path, headers=owner | {"Idempotency-Key": str(uuid4())}, json=followup
        )
        return response.status_code, response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(send, range(2)))
    assert sorted(status for status, _ in responses) == [201, 409]
    assert client.get("/api/v1/me/question-allowance", headers=owner).json()["used"] == 3
    with engine.connect() as db:
        latest = db.execute(
            text(
                "SELECT * FROM app.question_runs WHERE conversation_id=:id ORDER BY id DESC LIMIT 1"
            ),
            {"id": UUID(conversation)},
        ).one()
    saved = Execution.model_validate(latest.execution)
    assert saved.context_run_ids == [UUID(run["id"])]
    job = Job(latest.id, latest.owner_id, latest.collection_id, latest.question, uuid4(), saved)

    async def context() -> list[dict[str, str]]:
        async_engine = create_async_engine(
            engine.url, connect_args=CONNECT_ARGS, hide_parameters=True
        )
        try:
            async with async_engine.begin() as db:
                return await recent_context(db, job)
        finally:
            await async_engine.dispose()

    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        assert runner.run(context()) == [
            {"question": payload["question"], "answer": "Sixty seconds"}
        ]
    first_page = client.get(history_path + "?limit=1", headers=owner).json()
    assert first_page["items"][0]["id"] == str(latest.id)
    second_page = client.get(
        history_path + "?limit=1&before=" + first_page["next_before"], headers=owner
    ).json()
    assert second_page["items"][0]["id"] == run["id"] and second_page["next_before"] is None

    # Even corrupted context references cannot cross conversation boundaries.
    job.execution.context_run_ids = [UUID(alien["id"])]
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        assert runner.run(context()) == []
    job.execution.context_run_ids = [UUID(run["id"])]
    changed = client.post(
        path, headers=headers, json=payload | {"conversation_id": alien["conversation_id"]}
    )
    assert changed.status_code == 409
    assert (
        client.post(
            f"/api/v1/collections/{wrong_collection}/questions",
            headers=owner | {"Idempotency-Key": str(uuid4())},
            json=followup,
        ).status_code
        == 404
    )
    page = client.get(root + "/conversations?limit=1", headers=owner).json()
    older = client.get(
        root + "/conversations?limit=1&before=" + page["next_before"], headers=owner
    ).json()
    assert page["items"][0]["id"] != older["items"][0]["id"]
    assert client.delete(root + "/sources/" + source_id, headers=owner).status_code == 204
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        assert runner.run(context()) == []
    history = client.get(history_path, headers=owner).json()["items"]
    invalid = next(item for item in history if item["id"] == run["id"])
    assert invalid["status"] == "failed" and invalid["answer"] is None
    print("[conversations] Ownership, paging, replay, concurrency and invalidated context passed.")
