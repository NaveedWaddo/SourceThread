"""Small text-generation contract; retrieval and authorization belong to the caller."""

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

Provider = Literal["azure_openai", "bedrock"]


class ValueModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)


class Message(ValueModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=64000, repr=False)


class GenerationRequest(ValueModel):
    system: str = Field(min_length=1, max_length=32000, repr=False)
    messages: tuple[Message, ...] = Field(min_length=1, max_length=32, repr=False)
    max_output_tokens: int = Field(default=1024, ge=1, le=4096)


class Usage(ValueModel):
    # Unknown usage is None, never a fabricated zero. Cache/reasoning counts are subsets.
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    cached_input_tokens: int | None = Field(default=None, ge=0)
    reasoning_output_tokens: int | None = Field(default=None, ge=0)


class GenerationResult(ValueModel):
    catalog_id: str
    provider: Provider
    target: str
    configured_version: str
    reported_model: str | None = None
    provider_request_id: str | None = None
    text: str = Field(repr=False)
    outcome: Literal["completed", "truncated", "blocked"]
    usage: Usage
    duration_ms: float = Field(ge=0)


class EmbeddingResult(ValueModel):
    catalog_id: str
    target: str
    configured_version: str
    reported_model: str
    vectors: tuple[tuple[float, ...], ...] = Field(repr=False)
    usage: Usage
    duration_ms: float = Field(ge=0)


class ProviderError(RuntimeError):
    """Safe to log; never contains SDK exception text, credentials, or document text."""

    def __init__(self, code: str, *, outcome_unknown: bool = False) -> None:
        self.code = code
        self.outcome_unknown = outcome_unknown
        super().__init__(f"Model provider error: {code}")


class GenerationAdapter(Protocol):
    async def generate(self, request: GenerationRequest) -> GenerationResult: ...
