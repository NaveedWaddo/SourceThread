"""Exercise permission and consent changes with the real worker and a recording model."""

import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi.testclient import TestClient
from langgraph.checkpoint.base import BaseCheckpointSaver
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.contracts import GenerationRequest, GenerationResult, Usage
from sourcethread.answers import investigation
from sourcethread.answers.__main__ import process_one
from sourcethread.retrieval.service import Retriever

PATH = "/api/v1/me/memory"
NOTES = PATH + "/notes"
PRIVATE = "private-memory-synthetic-82"


async def check_memory(
    client: TestClient,
    engine: Engine,
    async_engine: AsyncEngine,
    retriever: Retriever,
    saver: BaseCheckpointSaver[str],
    root: str,
    owner: dict[str, str],
    other: dict[str, str],
) -> None:
    assert client.get(PATH).status_code == 401
    initial = client.get(PATH, headers=owner)
    assert "no-store" in initial.headers["cache-control"]
    assert initial.json() == {"enabled": False, "items": [], "limit": 6}
    note = {"kind": "preference", "body": PRIVATE}
    for bad in [
        note | {"owner_id": str(uuid4())},
        note | {"kind": "system"},
        note | {"body": PRIVATE + "\x00"},
        note | {"body": "📚" * 241},
        note | {"body": " "},
    ]:
        invalid = client.post(NOTES, headers=owner, json=bad)
        assert invalid.status_code == 422 and PRIVATE not in invalid.text
    assert client.put(PATH, headers=owner, json={"enabled": "false"}).status_code == 422
    created = client.post(NOTES, headers=owner, json=note)
    assert created.status_code == 201
    item = NOTES + "/" + created.json()["id"]
    assert client.post(NOTES, headers=owner, json=note).json() == created.json()
    assert client.get(PATH, headers=other).json()["items"] == []
    assert client.put(item, headers=other, json=note).status_code == 404
    assert client.delete(item, headers=other).status_code == 404
    alien = client.post(NOTES, headers=other, json={"kind": "background", "body": "alien-marker"})
    assert alien.status_code == 201
    assert client.put(PATH, headers=other, json={"enabled": True}).status_code == 200
    assert client.get("/api/v1/me/question-allowance", headers=owner).json()["used"] == 0

    def submit(conversation: str | None = None, mode: str = "answer") -> str:
        response = client.post(
            root + "/questions",
            headers=owner | {"Idempotency-Key": str(uuid4())},
            json={
                "question": "When do cache entries expire?",
                "conversation_id": conversation,
                "mode": mode,
            },
        )
        assert response.status_code == 201
        return str(response.json()["run"]["id"])

    def switch(enabled: bool) -> None:
        assert client.put(PATH, headers=owner, json={"enabled": enabled}).json() == {
            "enabled": enabled
        }

    class Recorder:
        def __init__(self) -> None:
            self.calls: list[GenerationRequest] = []
            self.revoke = False
            self.citation = "S1"

        async def generate(
            self, request: GenerationRequest, *, model_id: str | None = None
        ) -> GenerationResult:
            self.calls.append(request)
            assert model_id is not None
            model = load_catalog().select(model_id, "generation")
            if self.revoke:
                switch(False)
            decision = request.system == investigation.SYSTEM
            body = (
                {"action": "finish", "query": None}
                if decision
                else {
                    "outcome": "answered",
                    "parts": [{"citations": [self.citation], "text": "Sixty seconds."}],
                }
            )
            return GenerationResult(
                catalog_id=model.id,
                provider=model.provider,
                target=model.target,
                configured_version=model.version,
                text=json.dumps(body),
                outcome="completed",
                usage=Usage(input_tokens=12, output_tokens=8),
                duration_ms=1,
            )

    model = Recorder()

    async def process(run: str, *, expected: bool, status: str = "completed") -> str:
        model.calls.clear()
        assert await process_one(async_engine, retriever, model, saver)
        response = client.get(root + "/questions/" + run, headers=owner)
        assert response.status_code == 200 and PRIVATE not in response.text
        result = response.json()
        assert result["status"] == status, result["failure"]
        assert result["memory_used"] == expected
        assert "alien-marker" not in model.calls[-1].messages[0].text
        payload = json.loads(model.calls[-1].messages[0].text)
        assert ("account_memory" in payload) == expected
        if status == "failed":
            assert result["answer"] is None and "generation" in result["usage"]
        else:
            assert result["answer"]["parts"][0]["citations"] == ["S1"]
        return str(result["conversation_id"])

    await process(submit(), expected=False)
    before_enable = submit()
    switch(True)
    await process(before_enable, expected=False)
    first = await process(submit(), expected=True)
    assert len(model.calls) == 1
    assert json.loads(model.calls[0].messages[0].text)["account_memory"] == [note]
    second = await process(submit(mode="investigate"), expected=True)
    assert first != second and len(model.calls) == 2
    assert PRIVATE not in model.calls[0].messages[0].text
    assert PRIVATE in model.calls[1].messages[0].text
    assert PRIVATE not in model.calls[1].system
    # Personalized replies stay out of tool planning even in the same conversation.
    await process(submit(first, mode="investigate"), expected=True)
    decision = json.loads(model.calls[0].messages[0].text)
    assert decision["conversation_context"][0]["answer"] == ""
    assert "Sixty seconds." not in decision["previous_queries"][0]
    assert PRIVATE not in model.calls[0].messages[0].text
    final = json.loads(model.calls[1].messages[0].text)
    assert final["conversation_context"][0]["answer"] == "Sixty seconds."
    queued = submit()
    edited = {"kind": "background", "body": PRIVATE + "-edited"}
    assert client.put(item, headers=owner, json=edited).status_code == 200
    await process(queued, expected=False)
    await process(submit(first), expected=True)
    payload = json.loads(model.calls[0].messages[0].text)
    assert payload["account_memory"] == [edited]
    assert payload["conversation_context"][0]["answer"] == ""
    model.citation = "account_memory"
    await process(submit(), expected=True, status="failed")
    model.citation = "S1"
    model.revoke = True
    await process(submit(), expected=True, status="failed")
    model.revoke = False
    assert client.get(PATH, headers=owner).json()["items"][0]["body"] == edited["body"]
    switch(True)
    queued = submit()
    assert client.delete(item, headers=owner).status_code == 204
    await process(queued, expected=False)
    await process(submit(), expected=False)
    assert client.get(PATH, headers=owner).json()["items"] == []
    with engine.connect() as db:
        assert not db.scalar(
            text("""SELECT EXISTS (SELECT 1 FROM app.question_runs
            WHERE execution::text LIKE :marker)"""),
            {"marker": "%" + PRIVATE + "%"},
        )
    async for checkpoint in saver.alist(None):
        assert PRIVATE not in repr(checkpoint)

    def add(index: int) -> int:
        return client.post(NOTES, headers=owner, json=note | {"body": str(index)}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(add, range(7))) == [201] * 6 + [409]
    for entry in client.get(PATH, headers=owner).json()["items"]:
        assert client.delete(NOTES + "/" + entry["id"], headers=owner).status_code == 204
    switch(False)
    assert client.delete(NOTES + "/" + alien.json()["id"], headers=other).status_code == 204
    assert client.put(PATH, headers=other, json={"enabled": False}).status_code == 200
    print("[memory] Consent, scope, cross-chat use, citations, edits and revocation passed.")
