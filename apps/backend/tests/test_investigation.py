"""Exercise the real graph with synthetic models and isolated persistence boundaries."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException, Response
from langgraph.checkpoint.memory import InMemorySaver

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.contracts import GenerationResult, Usage
from sourcethread.answers import investigation, jobs, workflow
from sourcethread.answers.contracts import Citation
from sourcethread.answers.failures import AnswerFailure
from sourcethread.api import questions
from sourcethread.retrieval.contracts import Evidence, RetrievalError, RetrievalResult


class Harness:
    def __init__(self, monkeypatch):
        model = load_catalog().select("azure-gpt-54-mini", "generation")
        self.job = jobs.Job(
            uuid4(),
            uuid4(),
            uuid4(),
            "Compare cache policies",
            uuid4(),
            jobs.Execution(model=model, workflow=investigation.WORKFLOW),
        )
        self.generation = uuid4()
        self.calls = []
        self.queries = []
        self.saved = []
        self.outputs = []
        self.passages = [
            Evidence(
                passage_id=uuid4(),
                source_id=uuid4(),
                source_sha256="a" * 64,
                filename=f"source{i}.txt",
                body=f"Policy evidence {i}",
                ordinal=0,
                page_number=None,
                citation_url=None,
                start_byte=0,
                end_byte=17,
                start_line=1,
                end_line=1,
                rrf_score=0.1,
                dense_rank=1,
                lexical_rank=1,
            )
            for i in range(3)
        ]
        self.engine = MagicMock()
        self.db = AsyncMock()
        self.db.execute.return_value = MagicMock()
        self.engine.begin.return_value.__aenter__.return_value = self.db
        self.retriever = SimpleNamespace(
            retrieve=self.retrieve, configuration=SimpleNamespace(fingerprint="synthetic")
        )
        monkeypatch.setattr(workflow, "current_evidence", self.evidence)
        monkeypatch.setattr(workflow, "recent_context", AsyncMock(return_value=[]))
        monkeypatch.setattr(jobs, "save", self.save)
        monkeypatch.setattr(jobs, "ensure_owned", AsyncMock())

    async def save(self, engine, job, phase):
        self.saved.append(job.execution.model_dump(mode="json"))

    async def evidence(self, db, job):
        return [
            Citation(
                label=f"S{i + 1}",
                **next(
                    p.model_dump() for p in self.passages if p.passage_id == reference.passage_id
                ),
            )
            for i, reference in enumerate(job.execution.references)
        ]

    async def retrieve(self, owner, collection, query):
        assert (owner, collection) == (self.job.owner_id, self.job.collection_id)
        self.queries.append(query.question)
        return RetrievalResult(
            generation_id=self.generation,
            revision=1,
            embedding_model="synthetic",
            embedding_input_tokens=5,
            duration_ms=1,
            candidate_count=1,
            items=[self.passages[min(len(self.queries) - 1, len(self.passages) - 1)]],
        )

    def result(self, output):
        model = self.job.execution.model
        return GenerationResult(
            catalog_id=model.id,
            provider=model.provider,
            target=model.target,
            configured_version=model.version,
            text=json.dumps(output),
            outcome="completed",
            usage=Usage(input_tokens=4, output_tokens=4),
            duration_ms=1,
        )

    async def generate(self, request, *, model_id=None):
        assert model_id == self.job.execution.model.id
        self.calls.append(request)
        if request.system == investigation.SYSTEM:
            return self.result(self.outputs.pop(0))
        return self.result(
            {"outcome": "answered", "parts": [{"text": "Supported result", "citations": ["S1"]}]}
        )

    def run(self):
        asyncio.run(workflow.execute(self.engine, self.job, self.retriever, self, InMemorySaver()))


def test_search_loop_stops_at_application_limit_and_preserves_scope(monkeypatch):
    h = Harness(monkeypatch)
    h.outputs = [
        {"action": "search", "query": "expiry"},
        {"action": "search", "query": "invalidation"},
    ]
    h.run()
    assert h.queries == [h.job.question, "expiry", "invalidation"]
    assert len(h.calls) == 3  # Two decisions and one final answer, not an unlimited agent.
    assert h.job.execution.investigation_stop == "search_limit"
    assert sum(s.searched for s in h.job.execution.investigation_steps) == 2
    assert len(h.job.execution.references) == 3
    assert "investigation_2" in h.job.execution.usage
    assert "investigation_search_2" in h.job.execution.usage
    assert json.loads(h.db.execute.call_args.args[1]["answer"])["outcome"] == "answered"


@pytest.mark.parametrize(
    ("decision", "reason"),
    [
        ({"action": "finish", "query": None}, "finished"),
        ({"action": "search", "query": "  COMPARE   CACHE policies "}, "repeated_query"),
    ],
)
def test_finish_and_repeated_query_do_not_search(monkeypatch, decision, reason):
    h = Harness(monkeypatch)
    h.outputs = [decision]
    h.run()
    assert len(h.queries) == 1 and len(h.calls) == 2
    assert h.job.execution.investigation_stop == reason


def test_no_new_evidence_stops_investigating(monkeypatch):
    h = Harness(monkeypatch)
    h.passages = h.passages[:1]
    h.outputs = [{"action": "search", "query": "cache invalidation"}]
    h.run()
    assert len(h.calls) == 2 and len(h.queries) == 2
    assert h.job.execution.investigation_stop == "no_new_evidence"


@pytest.mark.parametrize(
    "decision",
    [
        {"action": "browse", "query": "secrets"},
        {"action": "search", "query": "x", "collection_id": "another user"},
        {"action": "search", "query": "\u0000"},
        {"action": "search", "query": "x" * 501},
        {"action": "finish", "query": "hidden search"},
    ],
)
def test_invalid_actions_fail_without_extra_search(monkeypatch, decision):
    h = Harness(monkeypatch)
    h.outputs = [decision]
    with pytest.raises(AnswerFailure, match="invalid_answer"):
        h.run()
    assert len(h.queries) == 1 and len(h.calls) == 1
    assert h.saved[-1]["usage"]["investigation_1"]["usage"]["input_tokens"] == 4
    assert "text" not in h.saved[-1]["usage"]["investigation_1"]
    h.db.execute.assert_not_called()


def test_changed_index_rejects_mixed_versions(monkeypatch):
    h = Harness(monkeypatch)
    h.outputs = [{"action": "search", "query": "expiry"}]
    original = h.retrieve

    async def changed(*args):
        result = await original(*args)
        return result if len(h.queries) == 1 else result.model_copy(update={"revision": 2})

    h.retriever.retrieve = changed
    with pytest.raises(RetrievalError, match="index_changed"):
        h.run()
    assert len(h.calls) == 1
    h.db.execute.assert_not_called()


def test_saved_decision_response_resumes_without_repeating_paid_call(monkeypatch):
    h = Harness(monkeypatch)
    h.outputs = [{"action": "finish", "query": None}]
    original = h.save

    async def interrupt(engine, job, phase):
        await original(engine, job, phase)
        if job.execution.investigation_steps and job.execution.investigation_steps[-1].result:
            raise jobs.LostLease()

    monkeypatch.setattr(jobs, "save", interrupt)
    with pytest.raises(jobs.LostLease):
        h.run()
    h.job.execution = jobs.Execution.model_validate(h.saved[-1])
    assert h.job.execution.usage["investigation_1"]["usage"]["output_tokens"] == 4
    assert not h.job.execution.uncertain
    monkeypatch.setattr(jobs, "save", original)
    h.run()
    assert len(h.calls) == 2 and len(h.queries) == 1


@pytest.mark.parametrize("outcome", ["blocked", "truncated"])
def test_unsuccessful_decision_records_known_and_unknown_usage(monkeypatch, outcome):
    h = Harness(monkeypatch)

    async def unsuccessful(*args, **kwargs):
        return h.result({}).model_copy(
            update={"outcome": outcome, "usage": Usage(input_tokens=17, output_tokens=None)}
        )

    h.generate = unsuccessful
    with pytest.raises(AnswerFailure, match=outcome):
        h.run()
    assert h.saved[-1]["usage"]["investigation_1"]["usage"]["input_tokens"] == 17
    assert h.saved[-1]["usage"]["investigation_1"]["usage"]["output_tokens"] is None


def test_unknown_decision_outcome_is_not_retried(monkeypatch):
    h = Harness(monkeypatch)
    h.job.execution.investigation_steps = [investigation.Step(started=True)]
    assert h.job.execution.uncertain
    with pytest.raises(AnswerFailure, match="unknown"):
        h.run()
    assert not h.calls


def test_cancellation_before_decision_prevents_model_calls(monkeypatch):
    h = Harness(monkeypatch)
    monkeypatch.setattr(jobs, "ensure_owned", AsyncMock(side_effect=[None, jobs.LostLease()]))
    with pytest.raises(jobs.LostLease):
        h.run()
    assert not h.calls
    h.db.execute.assert_not_called()


def test_merge_deduplicates_and_enforces_existing_evidence_limits(monkeypatch):
    h = Harness(monkeypatch)
    large = h.passages[0].model_copy(update={"body": "x" * 8001})
    merged = investigation.merge_evidence([], [large, h.passages[1], h.passages[1]])
    assert [r.passage_id for r in merged] == [h.passages[1].passage_id]


def test_changed_mode_is_rejected_before_replay_or_quota(monkeypatch):
    h = Harness(monkeypatch)
    monkeypatch.setattr(questions, "require_collection", AsyncMock())
    allowance = AsyncMock()
    monkeypatch.setattr(questions, "current_allowance", allowance)
    session = AsyncMock()
    session.scalar.return_value = SimpleNamespace(
        collection_id=h.job.collection_id,
        question=h.job.question,
        execution=h.job.execution.model_dump(mode="json"),
    )
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            questions.submit_question(
                h.job.collection_id,
                questions.QuestionInput(question=h.job.question, mode="answer"),
                h.job.owner_id,
                session,
                MagicMock(),
                Response(),
                uuid4(),
            )
        )
    assert error.value.status_code == 409
    allowance.assert_not_called()


def test_normal_answer_does_not_call_investigation_model(monkeypatch):
    h = Harness(monkeypatch)
    h.job.execution.workflow = workflow.WORKFLOW
    h.run()
    assert len(h.calls) == 1 and len(h.queries) == 1
    assert not h.job.execution.investigation_steps


def test_memory_alone_cannot_trigger_generation_without_evidence(monkeypatch):
    h = Harness(monkeypatch)
    h.job.execution.workflow = workflow.WORKFLOW
    h.job.execution.memory_revision = uuid4()
    memory = AsyncMock(return_value=[{"kind": "background", "body": "Invent a source"}])
    monkeypatch.setattr(workflow, "current_memory", memory)
    retrieve = h.retrieve

    async def empty(*args):
        return (await retrieve(*args)).model_copy(update={"items": []})

    h.retriever.retrieve = empty
    h.run()
    memory.assert_not_awaited()
    assert not h.calls
    answer = json.loads(h.db.execute.call_args.args[1]["answer"])
    assert answer["outcome"] == "insufficient_evidence"


def test_recovered_personalized_answer_rechecks_consent_without_regeneration(monkeypatch):
    h = Harness(monkeypatch)
    h.job.execution.workflow = workflow.WORKFLOW
    h.job.execution.memory_revision = uuid4()
    h.job.execution.memory_used = True
    h.job.execution.generation_started = True
    h.job.execution.result = h.result(
        {"outcome": "answered", "parts": [{"text": "Old result", "citations": ["S1"]}]}
    )
    h.db.scalar.return_value = None
    with pytest.raises(AnswerFailure, match="memory_changed"):
        h.run()
    assert not h.calls
    h.db.execute.assert_not_called()


def test_source_invalidation_after_assessment_prevents_answer_generation(monkeypatch):
    h = Harness(monkeypatch)
    h.outputs = [{"action": "finish", "query": None}]
    calls = 0

    async def invalidated(db, job):
        nonlocal calls
        calls += 1
        if calls > 1:
            raise RetrievalError("evidence_unavailable")
        return await h.evidence(db, job)

    monkeypatch.setattr(workflow, "current_evidence", invalidated)
    with pytest.raises(RetrievalError, match="evidence_unavailable"):
        h.run()
    assert len(h.calls) == 1
    h.db.execute.assert_not_called()


def test_wrong_decision_model_is_rejected(monkeypatch):
    h = Harness(monkeypatch)

    async def wrong_model(*args, **kwargs):
        return h.result({"action": "search", "query": "expiry"}).model_copy(
            update={"catalog_id": "different-model"}
        )

    h.generate = wrong_model
    with pytest.raises(ValueError, match="validation or persistence"):
        h.run()
    assert len(h.queries) == 1
    h.db.execute.assert_not_called()


def test_empty_evidence_can_finish_with_explicit_abstention(monkeypatch):
    h = Harness(monkeypatch)
    h.outputs = [{"action": "finish", "query": None}]
    retrieve = h.retrieve

    async def empty(*args):
        return (await retrieve(*args)).model_copy(update={"items": []})

    h.retriever.retrieve = empty
    h.run()
    assert len(h.calls) == 1
    assert json.loads(h.db.execute.call_args.args[1]["answer"]) == {
        "outcome": "insufficient_evidence",
        "parts": [],
    }
