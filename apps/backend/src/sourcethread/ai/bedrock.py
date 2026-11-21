"""Bedrock Converse adapter; the synchronous AWS SDK runs off the event loop."""

import asyncio
from time import perf_counter
from typing import TYPE_CHECKING

from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    NoCredentialsError,
    PartialCredentialsError,
)
from pydantic import ValidationError

from sourcethread.ai.catalog import ModelEntry
from sourcethread.ai.contracts import GenerationRequest, GenerationResult, ProviderError, Usage

if TYPE_CHECKING:
    from mypy_boto3_bedrock_runtime import BedrockRuntimeClient
    from mypy_boto3_bedrock_runtime.type_defs import ConverseResponseTypeDef, MessageTypeDef


def bedrock_error(error: BotoCoreError | ClientError) -> ProviderError:
    if isinstance(error, (NoCredentialsError, PartialCredentialsError)):
        return ProviderError("authentication")
    if isinstance(error, ClientError):
        code = error.response.get("Error", {}).get("Code", "")
        mapped = {
            "AccessDeniedException": "access_denied",
            "UnrecognizedClientException": "authentication",
            "ExpiredTokenException": "authentication",
            "ThrottlingException": "rate_limited",
            "ResourceNotFoundException": "model_unavailable",
            "ValidationException": "request",
            "ModelTimeoutException": "timeout",
            "ServiceUnavailableException": "provider_unavailable",
            "InternalServerException": "provider_unavailable",
        }.get(code, "provider_unavailable")
        return ProviderError(mapped, outcome_unknown=mapped in {"timeout", "provider_unavailable"})
    # The SDK may have sent a request before a transport error; do not silently retry.
    return ProviderError("connection", outcome_unknown=True)


class BedrockGeneration:
    def __init__(self, client: "BedrockRuntimeClient", model: ModelEntry) -> None:
        self.client = client
        self.model = model

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        messages: list[MessageTypeDef] = [
            {"role": message.role, "content": [{"text": message.text}]}
            for message in request.messages
        ]
        started = perf_counter()
        try:
            response = await asyncio.to_thread(
                self.client.converse,
                modelId=self.model.target,
                system=[{"text": request.system}],
                messages=messages,
                inferenceConfig={"maxTokens": request.max_output_tokens},
            )
        except (BotoCoreError, ClientError) as error:
            raise bedrock_error(error) from None
        return self._normalize(response, (perf_counter() - started) * 1000)

    def _normalize(
        self, response: "ConverseResponseTypeDef", duration_ms: float
    ) -> GenerationResult:
        try:
            reason = response["stopReason"]
            if reason in {"guardrail_intervened", "content_filtered"}:
                outcome = "blocked"
                text = ""
            else:
                text = "".join(
                    block.get("text", "") for block in response["output"]["message"]["content"]
                )
                if reason == "max_tokens":
                    outcome = "truncated"
                elif reason in {"end_turn", "stop_sequence"} and text:
                    outcome = "completed"
                else:
                    raise ProviderError("response_invalid", outcome_unknown=True)
            counts = response.get("usage", {})
            return GenerationResult(
                catalog_id=self.model.id,
                provider="bedrock",
                target=self.model.target,
                configured_version=self.model.version,
                # Converse does not report an independent resolved model version.
                reported_model=None,
                provider_request_id=response.get("ResponseMetadata", {}).get("RequestId"),
                text=text,
                outcome=outcome,
                usage=Usage(
                    input_tokens=counts.get("inputTokens"),
                    output_tokens=counts.get("outputTokens"),
                    cached_input_tokens=counts.get("cacheReadInputTokens"),
                ),
                duration_ms=duration_ms,
            )
        except (AttributeError, KeyError, TypeError, ValidationError):
            raise ProviderError("response_invalid", outcome_unknown=True) from None
