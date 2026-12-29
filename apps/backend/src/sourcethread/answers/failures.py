"""Public recovery messages: never expose provider, parser or database exception text."""

from typing import Literal

from sourcethread.ai.contracts import ProviderError
from sourcethread.core.config import ConfigurationError
from sourcethread.retrieval.contracts import RetrievalError


class AnswerFailure(RuntimeError):
    def __init__(
        self, code: Literal["invalid_answer", "blocked", "truncated", "unknown", "memory_changed"]
    ) -> None:
        self.code = code
        super().__init__(code)


def failure_message(error: Exception) -> str:
    if isinstance(error, AnswerFailure):
        return {
            "memory_changed": (
                "Your memory settings changed while the answer was being written. "
                "The answer was discarded. You can submit a new question."
            ),
            "invalid_answer": (
                "The answer did not pass citation or format checks and was not saved. "
                "You can submit the question again."
            ),
            "blocked": "The model declined this request. Try rephrasing your question.",
            "truncated": (
                "The answer exceeded its length limit and was not saved. Try a narrower question."
            ),
            "unknown": (
                "Generation was interrupted; the model may have processed it. "
                "It was not automatically retried. You can submit a new question."
            ),
        }[error.code]
    if isinstance(error, RetrievalError):
        if error.code in {
            "index_changed_retry_required",
            "evidence_changed_retry_required",
            "evidence_unavailable",
        }:
            return (
                "Sources changed during processing. Review your documents and wait for indexing "
                "to finish before submitting again."
            )
        if error.code == "index_not_ready":
            return (
                "Your sources are not ready. Review your documents and wait for indexing "
                "to finish before submitting again."
            )
        if error.code == "embedding_failed":
            return (
                "The search model is unavailable. Try later; if this continues, "
                "contact the application owner to check model access."
            )
        return (
            "Source search is unavailable. Review your documents; if indexing has failed "
            "or this continues, contact the application owner to restore search."
        )
    if isinstance(error, ProviderError):
        if error.code in {"authentication", "access_denied", "model_unavailable"}:
            return (
                "The application cannot access its answer model. Contact the application owner "
                "to restore model access before submitting again."
            )
        if error.code == "rate_limited":
            return (
                "The model is busy or its allowance is exhausted. Wait before submitting again; "
                "if this continues, contact the application owner."
            )
        if error.code == "timeout":
            return (
                "The model did not respond in time and may have processed the request. "
                "It was not automatically retried. Try later."
            )
        if error.outcome_unknown:
            return failure_message(AnswerFailure("unknown"))
        return (
            "The model could not complete this request. Try later; if this continues, "
            "contact the application owner."
        )
    if isinstance(error, TimeoutError):
        return (
            "Processing timed out. Any model request already sent may have been processed. "
            "It was not automatically retried. Try later."
        )
    if isinstance(error, ConfigurationError):
        return (
            "The application's model configuration changed or is unavailable. "
            "Contact the application owner before submitting again."
        )
    return (
        "Answer processing failed. If this continues, contact the application owner. "
        "You can submit a new question after the problem is resolved."
    )
