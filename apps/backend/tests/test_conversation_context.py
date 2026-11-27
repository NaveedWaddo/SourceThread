"""Retrieval context stays bounded and preserves the current question."""

import pytest

from sourcethread.answers.context import contextual_query
from sourcethread.retrieval.contracts import Query


@pytest.mark.parametrize("question", ["How long do they last?", "q" * 4000, "界" * 2666])
def test_context_query_preserves_question_within_both_limits(question: str) -> None:
    context = [{"question": "Redis cache entries", "answer": "界" * 1200}]
    result = contextual_query(question, context)
    assert result.startswith(question)
    assert len(result) <= 4000 and len(result.encode()) <= 8000
    assert Query(question=result)


def test_context_uses_latest_turn_and_is_optional() -> None:
    context = [
        {"question": "obsolete topic", "answer": "obsolete answer"},
        {"question": "Redis cache entries", "answer": "Sixty seconds"},
    ]
    assert contextual_query("How long?", []) == "How long?"
    result = contextual_query("How long?", context)
    assert "Redis" in result and "Sixty seconds" in result and "obsolete" not in result
