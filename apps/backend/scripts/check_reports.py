"""Real storage/API checks for saved reports, using synthetic answers and web content."""

import json
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from sourcethread.answers.jobs import Execution
from sourcethread.worker import process_one


def check_reports(client: TestClient, engine: Engine) -> None:
    def account() -> dict[str, str]:
        body = {"username": uuid4().hex, "password": uuid4().hex}
        assert client.post("/api/v1/auth/register", json=body).status_code == 201
        token = client.post("/api/v1/auth/login", json=body).json()["token"]
        return {"Authorization": "Bearer " + token}

    owner, other = account(), account()
    collection = client.post("/api/v1/collections", headers=owner, json={"name": "Reports"}).json()[
        "id"
    ]
    other_collection = client.post(
        "/api/v1/collections", headers=owner, json={"name": "Other"}
    ).json()["id"]
    root = f"/api/v1/collections/{collection}"
    reports = root + "/reports"
    source = client.post(
        root + "/sources/web", headers=owner, json={"url": "https://example.org/report-fixture"}
    ).json()["id"]
    with patch(
        "sourcethread.worker.read_document", return_value=(["Cache expiry is 60 seconds."], None)
    ):
        assert process_one(engine)

    def question() -> str:
        response = client.post(
            root + "/questions",
            headers=owner | {"Idempotency-Key": str(uuid4())},
            json={"question": "What is the cache expiry?"},
        )
        assert response.status_code == 201
        return str(response.json()["run"]["id"])

    def complete(run_id: str, *, outcome: str = "answered") -> None:
        with engine.begin() as db:
            passage = db.execute(
                text("SELECT * FROM app.passages WHERE source_id=:id"), {"id": UUID(source)}
            ).one()
            saved = db.execute(
                text("SELECT execution FROM app.question_runs WHERE id=:id"), {"id": UUID(run_id)}
            ).scalar_one()
            execution = Execution.model_validate(saved).model_dump(mode="json")
            execution["references"] = [
                {
                    "passage_id": str(passage.id),
                    "source_id": source,
                    "source_sha256": passage.source_sha256,
                }
            ]
            answer = {
                "outcome": outcome,
                "parts": [{"text": passage.body, "citations": ["S1"]}]
                if outcome == "answered"
                else [],
            }
            db.execute(
                text("""UPDATE app.question_runs SET status='completed', phase='complete',
                answer=CAST(:answer AS jsonb), execution=CAST(:execution AS jsonb) WHERE id=:id"""),
                {
                    "id": UUID(run_id),
                    "answer": json.dumps(answer),
                    "execution": json.dumps(execution),
                },
            )

    run = question()
    save = root + f"/questions/{run}/report"
    body = {"title": "Cache comparison"}
    assert client.post(save, headers=owner, json=body).status_code == 409  # queued
    assert client.post(save, headers=other, json=body).status_code == 404
    complete(run, outcome="insufficient_evidence")
    assert client.post(save, headers=owner, json=body).status_code == 409
    complete(run)
    quota = client.get("/api/v1/me/question-allowance", headers=owner).json()["used"]
    # Simultaneous retries must result in one report and never two quota charges.
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: client.post(save, headers=owner, json=body), range(2)))
    assert sorted(r.status_code for r in results) == [200, 201]
    report = results[0].json()
    assert all(r.json()["id"] == report["id"] for r in results)
    item = reports + "/" + report["id"]
    assert client.get(item).status_code == 401
    assert client.get(item, headers=other).status_code == 404
    assert client.get(reports, headers=other).status_code == 404
    assert client.patch(item, headers=other, json=body).status_code == 404
    assert client.delete(item, headers=other).status_code == 404
    wrong = f"/api/v1/collections/{other_collection}/reports/{report['id']}"
    assert client.get(wrong, headers=owner).status_code == 404
    assert client.patch(wrong, headers=owner, json=body).status_code == 404
    assert client.delete(wrong, headers=owner).status_code == 404
    assert (
        client.post(
            f"/api/v1/collections/{other_collection}/questions/{run}/report",
            headers=owner,
            json=body,
        ).status_code
        == 404
    )
    for title in ("", " ", "x" * 121, "bad\nname", "bad\x00name"):
        assert client.patch(item, headers=owner, json={"title": title}).status_code == 422
    assert client.patch(item, headers=owner, json={"title": "Renamed"}).status_code == 200
    assert client.post(save, headers=owner, json=body).json()["title"] == "Renamed"
    # Supplementary characters count once in the API/database, including on list/detail reads.
    for title in ("\U0001f4da" * 61, "\U0001f4da" * 120, "A\U0001f4da" * 60):
        assert client.patch(item, headers=owner, json={"title": title}).status_code == 200
        assert client.get(item, headers=owner).json()["title"] == title
        assert client.get(reports, headers=owner).json()["items"][0]["title"] == title
    assert client.patch(item, headers=owner, json={"title": "\U0001f4da" * 121}).status_code == 422
    detail = client.get(item, headers=owner).json()
    assert detail["run"]["answer"]["parts"][0]["citations"] == ["S1"]
    assert "60 seconds" in detail["run"]["citations"][0]["body"]
    assert client.get("/api/v1/me/question-allowance", headers=owner).json()["used"] == quota

    second = question()
    complete(second)
    second_report = client.post(
        root + f"/questions/{second}/report", headers=owner, json=body
    ).json()
    page = client.get(reports + "?limit=1", headers=owner).json()
    assert page["items"][0]["id"] == second_report["id"]
    older = client.get(reports + "?before=" + page["next_before"], headers=owner).json()
    assert [r["id"] for r in older["items"]] == [report["id"]]
    assert older["next_before"] is None
    assert client.delete(reports + "/" + second_report["id"], headers=owner).status_code == 204
    assert client.get(root + f"/questions/{second}", headers=owner).json()["answer"]
    assert client.get(reports + "/" + second_report["id"], headers=owner).status_code == 404

    # Successful page refresh invalidates the report; the old answer is never copied to it.
    assert client.post(root + f"/sources/{source}/refresh", headers=owner).status_code == 200
    with patch(
        "sourcethread.worker.read_document", return_value=(["Cache expiry is 90 seconds."], None)
    ):
        assert process_one(engine)
    invalidated = client.get(item, headers=owner).json()["run"]
    assert invalidated["status"] == "failed" and invalidated["answer"] is None
    assert not invalidated["citations"]
    assert (
        client.post(root + f"/questions/{second}/report", headers=owner, json=body).status_code
        == 409
    )
    # Saving the old answer again is an idempotent lookup, never resurrection.
    assert client.post(save, headers=owner, json=body).json()["id"] == report["id"]
    assert client.get(item, headers=owner).json()["run"]["answer"] is None

    third = question()
    complete(third)
    third_report = client.post(root + f"/questions/{third}/report", headers=owner, json=body).json()
    assert client.delete(root + f"/sources/{source}", headers=owner).status_code == 204
    deleted = client.get(reports + "/" + third_report["id"], headers=owner).json()["run"]
    assert deleted["answer"] is None and not deleted["citations"]
    assert client.get(reports, headers=owner).json()["items"]  # titles remain manageable
    print("[reports] Ownership, retries, quota, citations, pagination, refresh/deletion passed.")
