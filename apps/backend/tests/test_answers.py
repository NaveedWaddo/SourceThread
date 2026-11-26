"""Citation output validation and private error handling, without external calls."""

import asyncio
import json

import pytest

from sourcethread.answers.contracts import validate_answer
from sourcethread.answers.workflow import State, checkpoint_safe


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
