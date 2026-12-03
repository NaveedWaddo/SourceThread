"""Focused real-database checks, invoked by check_database.py."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.settings import ModelSettings
from sourcethread.api.questions import allowance_day
from sourcethread.core.auth import digest
from sourcethread.core.config import Settings


def check_questions(client: TestClient, target: Engine, settings: Settings) -> None:
    settings.daily_question_limit = 5

    def account() -> dict[str, str]:
        credentials = {"username": uuid4().hex, "password": uuid4().hex}
        assert client.post("/api/v1/auth/register", json=credentials).status_code == 201
        login = client.post("/api/v1/auth/login", json=credentials)
        assert login.status_code == 200
        return {"Authorization": "Bearer " + login.json()["token"]}

    owner, other = account(), account()
    collection = client.post(
        "/api/v1/collections", headers=owner, json={"name": "Questions"}
    ).json()["id"]
    second = client.post("/api/v1/collections", headers=owner, json={"name": "Other scope"}).json()[
        "id"
    ]
    path = f"/api/v1/collections/{collection}/questions"
    another_path = f"/api/v1/collections/{second}/questions"
    quota = "/api/v1/me/question-allowance"
    key = str(uuid4())
    headers = owner | {"Idempotency-Key": key}
    payload = {"question": "What does the document say?"}

    assert client.post(path, json=payload).status_code == 401
    assert (
        client.post(path, headers=other | {"Idempotency-Key": key}, json=payload).status_code == 404
    )
    assert client.post(path, headers=owner, json=payload).status_code == 422
    assert client.post(path, headers=headers, json={"question": "  "}).status_code == 422
    assert client.post(path, headers=headers, json={"question": "a\u0000b"}).status_code == 422
    assert client.get(quota, headers=owner).json()["used"] == 0
    assert client.get("/api/v1/models").status_code == 401
    menu = client.get("/api/v1/models", headers=owner)
    assert menu.status_code == 200 and menu.json()["default_id"] == "azure-gpt-54-mini"
    assert {item["id"] for item in menu.json()["items"]} == {
        "azure-gpt-54-mini",
        "azure-gpt-54-nano",
        "bedrock-nova-micro",
        "bedrock-nova-lite",
    }
    assert all(set(item) == {"id", "name", "provider"} for item in menu.json()["items"])
    for model_id in ["azure-embedding-3-large", "unknown-model", "https://untrusted.example"]:
        assert (
            client.post(
                path,
                headers=owner | {"Idempotency-Key": str(uuid4())},
                json=payload | {"model_id": model_id},
            ).status_code
            == 422
        )
    with patch(
        "sourcethread.api.models.load_model_settings",
        return_value=ModelSettings(
            _env_file=None,
            azure_enabled=False,
            bedrock_enabled=False,
        ),
    ):
        assert client.get("/api/v1/models", headers=owner).json() == {
            "items": [],
            "default_id": None,
        }
        assert client.post(path, headers=headers, json=payload).status_code == 422
    assert client.get(quota, headers=owner).json()["used"] == 0
    barrier = Barrier(4)

    def submit_same(_: int) -> tuple[int, str]:
        barrier.wait(timeout=10)
        response = client.post(path, headers=headers, json=payload)
        assert response.status_code in {200, 201}, "Concurrent replay failed"
        return response.status_code, response.json()["run"]["id"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        repeated = list(pool.map(submit_same, range(4)))
    assert sorted(status for status, _ in repeated) == [200, 200, 200, 201]
    assert len({run_id for _, run_id in repeated}) == 1
    run_id = repeated[0][1]
    assert (
        client.post(
            path, headers=headers, json=payload | {"model_id": "azure-gpt-54-mini"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            path, headers=headers, json=payload | {"model_id": "azure-gpt-54-nano"}
        ).status_code
        == 409
    )
    # Previously admitted requests remain replayable even if model settings become unavailable.
    with patch(
        "sourcethread.api.models.load_model_settings",
        side_effect=AssertionError("Replay read current settings"),
    ):
        original = client.post(path, headers=headers, json=payload)
        assert (
            original.status_code == 200
            and original.json()["run"]["model_id"] == "azure-gpt-54-mini"
        )
    with patch(
        "sourcethread.api.models.load_catalog",
        return_value=load_catalog().model_copy(update={"default_generation": "azure-gpt-54-nano"}),
    ):
        assert (
            client.post(path, headers=headers, json=payload).json()["run"]["model_id"]
            == "azure-gpt-54-mini"
        )
    assert client.get(quota, headers=owner).json()["used"] == 1

    assert client.get(path + "/" + run_id, headers=owner).json()["question"] == payload["question"]
    assert client.get(path + "/" + run_id, headers=other).status_code == 404
    assert client.get(another_path + "/" + run_id, headers=owner).status_code == 404
    assert client.post(path, headers=headers, json={"question": "Changed"}).status_code == 409
    assert client.post(another_path, headers=headers, json=payload).status_code == 409

    # Set a small test allowance. All collections share the account's remaining two questions.
    settings.daily_question_limit = 3
    barrier = Barrier(4)

    def submit_distinct(index: int) -> int:
        barrier.wait(timeout=10)
        response = client.post(
            path if index % 2 else another_path,
            headers=owner | {"Idempotency-Key": str(uuid4())},
            json=payload,
        )
        if response.status_code == 429:
            assert int(response.headers["Retry-After"]) > 0
            assert response.json()["detail"]["allowance"]["remaining"] == 0
        return response.status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(submit_distinct, range(4)))
    assert sorted(results) == [201, 201, 429, 429], "Concurrent submissions exceeded the allowance"
    assert client.get(quota, headers=owner).json()["used"] == 3
    assert client.post(path, headers=headers, json=payload).status_code == 200
    assert client.get(quota, headers=other).json()["used"] == 0

    with target.begin() as db:
        db.execute(text("UPDATE app.question_runs SET quota_day = quota_day - 1"))
    replay = client.post(path, headers=headers, json=payload)
    assert replay.json()["run"]["id"] == run_id and replay.json()["allowance"]["used"] == 0
    assert replay.headers["cache-control"] == "private, no-store"
    before, midnight = allowance_day(datetime(2026, 11, 18, 18, 29, 59, tzinfo=UTC))
    after, following = allowance_day(datetime(2026, 11, 18, 18, 30, tzinfo=UTC))
    assert after == before + timedelta(days=1) and following == midnight + timedelta(days=1)
    assert midnight.isoformat() == "2026-11-19T00:00:00+05:30"

    # Force a write failure after admission. Retrying the same key must still be possible.
    with target.begin() as db:
        db.execute(
            text("""
            CREATE FUNCTION app.reject_question_fixture() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'fixture rejection' USING ERRCODE='23514'; END $$;
        """)
        )
        db.execute(
            text(
                "CREATE TRIGGER reject_fixture BEFORE INSERT ON app.question_runs "
                "FOR EACH ROW EXECUTE FUNCTION app.reject_question_fixture()"
            )
        )
    new_headers = owner | {"Idempotency-Key": str(uuid4())}
    try:
        assert client.post(path, headers=new_headers, json=payload).status_code == 500
    finally:
        with target.begin() as db:
            db.execute(text("DROP TRIGGER reject_fixture ON app.question_runs"))
            db.execute(text("DROP FUNCTION app.reject_question_fixture()"))
    assert client.get(quota, headers=owner).json()["used"] == 0
    assert client.post(path, headers=new_headers, json=payload).status_code == 201
    assert client.get(quota, headers=owner).json()["used"] == 1

    # Expiration must reject reads, replays and new admissions without consuming quota.
    with target.begin() as db:
        count = db.scalar(text("SELECT count(*) FROM app.question_runs"))
        db.execute(
            text(
                "UPDATE app.login_sessions SET expires_at=now()-interval '1 second' "
                "WHERE token_digest=:digest"
            ),
            {"digest": digest(owner["Authorization"].removeprefix("Bearer "))},
        )
    for url in [quota, path + "/" + run_id, f"/api/v1/collections/{collection}/conversations"]:
        assert client.get(url, headers=owner).status_code == 401
    assert client.get(path + "/" + run_id + "/events", headers=owner).status_code == 401
    assert client.post(path + "/" + run_id + "/cancel", headers=owner).status_code == 401
    for key in [new_headers["Idempotency-Key"], str(uuid4())]:
        assert (
            client.post(path, headers=owner | {"Idempotency-Key": key}, json=payload).status_code
            == 401
        )
    with target.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM app.question_runs")) == count
