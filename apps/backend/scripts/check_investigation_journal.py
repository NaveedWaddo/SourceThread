"""Regression checks for terminal journals in the existing disposable answer database."""

import json
from typing import Literal
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from langgraph.checkpoint.base import BaseCheckpointSaver
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.contracts import GenerationRequest, GenerationResult, Usage
from sourcethread.answers import investigation, jobs
from sourcethread.answers.__main__ import process_one
from sourcethread.answers.contracts import Reference
from sourcethread.answers.evidence import INVALIDATE_ANSWERS
from sourcethread.retrieval.service import Retriever


class DecisionModel:
    def __init__(self, outcome: Literal["completed", "blocked", "truncated"] = "completed"):
        self.outcome = outcome
        self.calls = 0

    async def generate(
        self, request: GenerationRequest, *, model_id: str | None = None
    ) -> GenerationResult:
        assert request.system == investigation.SYSTEM
        self.calls += 1
        assert model_id is not None
        model = load_catalog().select(model_id, "generation")
        return GenerationResult(
            catalog_id=model.id,
            provider=model.provider,
            target=model.target,
            configured_version=model.version,
            text="private-investigation-regression-marker",
            outcome=self.outcome,
            usage=Usage(input_tokens=17, output_tokens=11),
            duration_ms=1,
        )


async def check_investigation_journal(
    client: TestClient,
    engine: Engine,
    async_engine: AsyncEngine,
    retriever: Retriever,
    saver: BaseCheckpointSaver[str],
    root: str,
    owner: dict[str, str],
    source_id: UUID,
) -> None:
    def submit() -> UUID:
        response = client.post(
            root + "/questions",
            headers=owner | {"Idempotency-Key": str(uuid4())},
            json={"question": "Compare cache evidence", "mode": "investigate"},
        )
        assert response.status_code == 201
        return UUID(response.json()["run"]["id"])

    def verify(run_id: UUID, status: str, expected_output: int | None = 11) -> None:
        response = client.get(root + "/questions/" + str(run_id), headers=owner)
        assert response.status_code == 200
        run = response.json()
        assert run["status"] == status and run["answer"] is None
        usage = run["usage"]["investigation_1"]
        assert usage["usage"]["input_tokens"] == 17
        assert usage["usage"]["output_tokens"] == expected_output
        assert "text" not in usage
        with engine.connect() as db:
            saved = db.scalar(
                text("SELECT execution FROM app.question_runs WHERE id=:id"), {"id": run_id}
            )
        assert "result" not in saved
        assert all("result" not in step for step in saved["investigation_steps"])
        assert "private-investigation-regression-marker" not in json.dumps(saved)

    for outcome in ("completed", "blocked", "truncated"):
        model = DecisionModel(outcome)
        run_id = submit()
        assert await process_one(async_engine, retriever, model, saver)
        verify(run_id, "failed")
        assert model.calls == 1

    original_save = jobs.save
    for action in ("cancel", "invalidate"):
        run_id = submit()

        async def stop_after_response(
            e: AsyncEngine, job: jobs.Job, phase: str, *, terminal_action: str = action
        ) -> None:
            await original_save(e, job, phase)
            if job.execution.investigation_steps and job.execution.investigation_steps[-1].result:
                if terminal_action == "cancel":
                    assert (
                        client.post(root + f"/questions/{job.id}/cancel", headers=owner).status_code
                        == 200
                    )
                else:
                    with engine.begin() as db:
                        db.execute(
                            INVALIDATE_ANSWERS,
                            {
                                "collection_id": job.collection_id,
                                "source_id": source_id,
                            },
                        )
                raise jobs.LostLease()

        with patch.object(jobs, "save", side_effect=stop_after_response):
            assert await process_one(async_engine, retriever, DecisionModel(), saver)
        verify(run_id, "cancelled" if action == "cancel" else "failed")

    # Exercise pre-fix journals too: response exists but safe usage was never saved.
    entry = load_catalog().select("azure-gpt-54-mini", "generation")
    result = GenerationResult(
        catalog_id=entry.id,
        provider=entry.provider,
        target=entry.target,
        configured_version=entry.version,
        text="private-investigation-regression-marker",
        outcome="completed",
        usage=Usage(input_tokens=17, output_tokens=None),
        duration_ms=1,
    )
    for action in ("cancel", "recovery_limit", "unknown", "invalidate"):
        run_id = submit()
        job = await jobs.claim(async_engine)
        assert job is not None and job.id == run_id
        job.execution.investigation_steps = [investigation.Step(started=True, result=result)]
        if action == "unknown":
            job.execution.investigation_steps.append(investigation.Step(started=True))
        # Bind the retained result to real source evidence for invalidation matching.
        with engine.connect() as db:
            reference = (
                db.execute(
                    text("""
                SELECT id AS passage_id, source_id, source_sha256 FROM app.passages
                WHERE source_id=:source LIMIT 1
            """),
                    {"source": source_id},
                )
                .mappings()
                .one()
            )
        job.execution.references = [Reference.model_validate(dict(reference))]
        await jobs.save(async_engine, job, "investigating")
        if action == "cancel":
            assert (
                client.post(root + f"/questions/{run_id}/cancel", headers=owner).status_code == 200
            )
        elif action == "invalidate":
            with engine.begin() as db:
                db.execute(
                    INVALIDATE_ANSWERS,
                    {
                        "collection_id": job.collection_id,
                        "source_id": source_id,
                    },
                )
        else:
            with engine.begin() as db:
                db.execute(
                    text("""
                    UPDATE app.question_runs SET lease_until=now(), attempts=:attempts WHERE id=:id
                """),
                    {"id": run_id, "attempts": 3 if action == "recovery_limit" else 1},
                )
            assert await jobs.claim(async_engine) is None
        verify(run_id, "cancelled" if action == "cancel" else "failed", None)
        # A stale worker must not put the raw response back or alter terminal status.
        await jobs.fail(async_engine, job, "late failure")
        try:
            await jobs.save(async_engine, job, "investigating")
            raise AssertionError("Stale worker restored a terminal journal")
        except jobs.LostLease:
            pass
        verify(run_id, "cancelled" if action == "cancel" else "failed", None)
    print(
        "[investigation] Failed usage, Stop, source invalidation, "
        "recovery cleanup and fencing passed"
    )
