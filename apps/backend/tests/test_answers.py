"""Citation output validation and private error handling, without external calls."""

import asyncio
import json

import pytest

from sourcethread.ai.contracts import ProviderError
from sourcethread.answers.contracts import validate_answer
from sourcethread.answers.failures import AnswerFailure, failure_message
from sourcethread.answers.workflow import State, checkpoint_safe
from sourcethread.core.config import ConfigurationError
from sourcethread.retrieval.contracts import RetrievalError


@pytest.mark.parametrize(
    "answer",
    [
        {"outcome": "answered", "parts": []},
        {"outcome": "insufficient_evidence", "parts": [{"text": "x", "citations": ["S1"]}]},
        {"outcome": "answered", "parts": [{"text": "x", "citations": []}]},
        {"outcome": "answered", "parts": [{"text": "x", "citations": ["S99"]}]},
        {"outcome": "answered", "parts": [{"text": "x", "citations": ["S1"], "url": "x"}]},
    ],
)
def test_reject_invalid_answers(answer: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        validate_answer(json.dumps(answer), {"S1"})


def test_supported_answer_and_abstention() -> None:
    answer = validate_answer(
        '{"outcome":"answered","parts":[{"text":"Evidence","citations":["S1"]}]}', {"S1"}
    )
    assert answer.parts[0].citations == ["S1"]
    assert not validate_answer('{"outcome":"insufficient_evidence","parts":[]}', set()).parts


def test_checkpoint_errors_do_not_contain_source_or_model_text() -> None:
    async def private_failure(_: State) -> State:
        raise ValueError("private model output")

    with pytest.raises(ValueError) as error:
        asyncio.run(checkpoint_safe(private_failure)({"run_id": "synthetic", "phase": "start"}))
    assert "private model output" not in str(error.value)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (ProviderError("authentication"), "restore model access"),
        (ProviderError("access_denied"), "restore model access"),
        (ProviderError("model_unavailable"), "restore model access"),
        (ProviderError("rate_limited"), "Wait before submitting"),
        (ProviderError("timeout", outcome_unknown=True), "may have processed"),
        (ProviderError("connection", outcome_unknown=True), "not automatically retried"),
        (TimeoutError("private request"), "Processing timed out"),
        (RetrievalError("index_not_ready"), "wait for indexing"),
        (RetrievalError("evidence_unavailable"), "Sources changed"),
        (RetrievalError("embedding_failed"), "check model access"),
        (RetrievalError("vector_index_unavailable"), "restore search"),
        (ConfigurationError("private config"), "configuration changed"),
        (AnswerFailure("invalid_answer"), "citation or format checks"),
        (AnswerFailure("blocked"), "rephrasing"),
        (AnswerFailure("truncated"), "narrower question"),
        (ValueError("private output"), "processing failed"),
    ],
)
def test_safe_recovery_messages(error: Exception, expected: str) -> None:
    message = failure_message(error)
    assert expected in message
    assert "private" not in message


def test_checkpoint_timeout_keeps_category_without_private_details() -> None:
    async def timeout(_: State) -> State:
        raise TimeoutError("private request")

    with pytest.raises(TimeoutError) as error:
        asyncio.run(checkpoint_safe(timeout)({"run_id": "synthetic", "phase": "start"}))
    assert not str(error.value)
