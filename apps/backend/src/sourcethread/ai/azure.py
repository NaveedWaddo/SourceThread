"""Azure OpenAI v1 Responses and embeddings, using operator-owned deployments."""

import math
from time import perf_counter

from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI, OpenAIError
from openai.types.responses import Response, ResponseInputParam
from pydantic import ValidationError

from sourcethread.ai.catalog import ModelEntry
from sourcethread.ai.contracts import (
    EmbeddingResult,
    GenerationRequest,
    GenerationResult,
    ProviderError,
    Usage,
)


def azure_error(error: OpenAIError) -> ProviderError:
    if isinstance(error, APITimeoutError):
        return ProviderError("timeout", outcome_unknown=True)
    if isinstance(error, APIConnectionError):
        return ProviderError("connection", outcome_unknown=True)
    if isinstance(error, APIStatusError):
        code = {
            401: "authentication",
            403: "access_denied",
            404: "model_unavailable",
            429: "rate_limited",
        }.get(error.status_code, "provider_unavailable" if error.status_code >= 500 else "request")
        return ProviderError(code, outcome_unknown=error.status_code >= 500)
    return ProviderError("response_invalid", outcome_unknown=True)


class AzureGeneration:
    def __init__(self, client: AsyncOpenAI, model: ModelEntry) -> None:
        self.client = client
        self.model = model

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        inputs: ResponseInputParam = [
            {"role": message.role, "content": message.text} for message in request.messages
        ]
        started = perf_counter()
        try:
            response = await self.client.responses.create(
                model=self.model.target,
                instructions=request.system,
                input=inputs,
                max_output_tokens=request.max_output_tokens,
                store=False,
            )
        except OpenAIError as error:
            raise azure_error(error) from None

        try:
            return self._normalize(response, (perf_counter() - started) * 1000)
        except (AttributeError, TypeError, ValidationError):
            raise ProviderError("response_invalid", outcome_unknown=True) from None

    def _normalize(self, response: Response, duration_ms: float) -> GenerationResult:
        refused = any(
            part.type == "refusal"
            for item in response.output
            if item.type == "message"
            for part in item.content
        )
        reason = response.incomplete_details.reason if response.incomplete_details else None
        if refused or reason == "content_filter":
            outcome = "blocked"
        elif response.status == "incomplete" and reason == "max_output_tokens":
            outcome = "truncated"
        elif response.status == "completed" and response.output_text:
            outcome = "completed"
        else:
            raise ProviderError("response_invalid", outcome_unknown=True)

        counts = response.usage
        try:
            return GenerationResult(
                catalog_id=self.model.id,
                provider="azure_openai",
                target=self.model.target,
                configured_version=self.model.version,
                reported_model=response.model,
                provider_request_id=response._request_id,
                text="" if outcome == "blocked" else response.output_text,
                outcome=outcome,
                usage=Usage(
                    input_tokens=counts.input_tokens if counts else None,
                    output_tokens=counts.output_tokens if counts else None,
                    cached_input_tokens=counts.input_tokens_details.cached_tokens
                    if counts
                    else None,
                    reasoning_output_tokens=(
                        counts.output_tokens_details.reasoning_tokens if counts else None
                    ),
                ),
                duration_ms=duration_ms,
            )
        except ValidationError:
            raise ProviderError("response_invalid", outcome_unknown=True) from None


class AzureEmbeddings:
    def __init__(self, client: AsyncOpenAI, model: ModelEntry) -> None:
        self.client = client
        self.model = model

    async def embed(self, texts: tuple[str, ...]) -> EmbeddingResult:
        # Keep a bounded transport batch; token-aware passage splitting belongs to ingestion.
        if not 1 <= len(texts) <= 32 or any(not t.strip() or len(t) > 16000 for t in texts):
            raise ValueError("Embed 1–32 nonempty passages, at most 16000 characters each")
        if self.model.dimensions is None:
            raise ValueError("Embedding dimensions are required")
        started = perf_counter()
        try:
            response = await self.client.embeddings.create(
                model=self.model.target,
                input=list(texts),
                encoding_format="float",
                dimensions=self.model.dimensions,
            )
        except OpenAIError as error:
            raise azure_error(error) from None

        try:
            ordered = sorted(response.data, key=lambda item: item.index)
            if [item.index for item in ordered] != list(range(len(texts))) or any(
                len(item.embedding) != self.model.dimensions
                or any(not math.isfinite(number) for number in item.embedding)
                for item in ordered
            ):
                raise ProviderError("response_invalid", outcome_unknown=True)
            return EmbeddingResult(
                catalog_id=self.model.id,
                target=self.model.target,
                configured_version=self.model.version,
                reported_model=response.model,
                vectors=tuple(tuple(item.embedding) for item in ordered),
                usage=Usage(input_tokens=response.usage.prompt_tokens),
                duration_ms=(perf_counter() - started) * 1000,
            )
        except (AttributeError, TypeError, ValidationError):
            raise ProviderError("response_invalid", outcome_unknown=True) from None
