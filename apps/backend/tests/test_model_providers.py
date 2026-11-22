"""Offline provider contract checks; HTTP transport and AWS responses are synthetic."""

import asyncio
import json
import os
import socket
from copy import deepcopy

import boto3
import httpx2
import pytest
from botocore.config import Config
from botocore.stub import Stubber
from openai import AsyncOpenAI
from pydantic import ValidationError

from sourcethread.ai.azure import AzureEmbeddings, AzureGeneration
from sourcethread.ai.bedrock import BedrockGeneration
from sourcethread.ai.catalog import Catalog, load_catalog
from sourcethread.ai.contracts import GenerationRequest, Message, ProviderError
from sourcethread.ai.runtime import ModelRuntime
from sourcethread.ai.settings import ModelSettings, load_model_settings
from sourcethread.core.config import ConfigurationError

CATALOG = load_catalog()
REQUEST = GenerationRequest(
    system="Use only supplied evidence.", messages=(Message(role="user", text="private question"),)
)


@pytest.fixture(autouse=True)
def forbid_network(monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("AI_"):
            monkeypatch.delenv(name)
    original_connect = socket.socket.connect

    def blocked(*args, **kwargs):
        raise AssertionError("Provider tests must never access the network")

    def local_connect(sock, address):
        # Windows implements asyncio's wake-up socketpair over loopback.
        if isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1"}:
            return original_connect(sock, address)
        return blocked()

    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket.socket, "connect", local_connect)


def azure_payload():
    return {
        "id": "resp_synthetic",
        "object": "response",
        "created_at": 0,
        "model": "gpt-5.4-mini-2026-03-17",
        "status": "completed",
        "incomplete_details": None,
        "output": [
            {
                "id": "msg_synthetic",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": "synthetic answer", "annotations": []}],
            }
        ],
        "usage": {
            "input_tokens": 12,
            "output_tokens": 8,
            "total_tokens": 20,
            "input_tokens_details": {"cached_tokens": 2, "cache_write_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 3},
        },
    }


def invoke_azure(handler, payload_request=REQUEST):
    async def run():
        async with AsyncOpenAI(
            api_key="synthetic-key",
            base_url="https://synthetic.openai.azure.com/openai/v1/",
            max_retries=0,
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
        ) as client:
            return await AzureGeneration(
                client, CATALOG.select("azure-gpt-54-mini", "generation")
            ).generate(payload_request)

    return asyncio.run(run())


def test_azure_wire_contract_and_usage():
    def handler(request):
        assert request.url.path == "/openai/v1/responses"
        body = json.loads(request.content)
        assert body == {
            "model": "gpt-5.4-mini",
            "instructions": REQUEST.system,
            "input": [{"role": "user", "content": "private question"}],
            "max_output_tokens": 1024,
            "store": False,
        }
        return httpx2.Response(200, json=azure_payload(), headers={"x-request-id": "azure-123"})

    result = invoke_azure(handler)
    assert result.text == "synthetic answer"
    assert result.outcome == "completed"
    assert result.provider_request_id == "azure-123"
    assert result.reported_model == "gpt-5.4-mini-2026-03-17"
    assert result.usage.input_tokens == 12
    assert result.usage.reasoning_output_tokens == 3
    assert result.duration_ms >= 0
    assert "synthetic answer" not in repr(result)
    assert "private question" not in repr(REQUEST)


@pytest.mark.parametrize(
    "reason,expected", [("max_output_tokens", "truncated"), ("content_filter", "blocked")]
)
def test_azure_incomplete_answer_is_not_success(reason, expected):
    payload = azure_payload()
    payload.update(status="incomplete", incomplete_details={"reason": reason})
    result = invoke_azure(lambda request: httpx2.Response(200, json=payload))
    assert result.outcome == expected
    if expected == "blocked":
        assert result.text == ""


@pytest.mark.parametrize(
    "status,code", [(401, "authentication"), (429, "rate_limited"), (503, "provider_unavailable")]
)
def test_azure_errors_are_redacted_and_not_retried(status, code):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx2.Response(
            status, json={"error": {"message": "private question synthetic-key"}}
        )

    with pytest.raises(ProviderError) as result:
        invoke_azure(handler)
    assert result.value.code == code
    assert "private" not in str(result.value)
    assert "synthetic-key" not in str(result.value)
    assert len(calls) == 1


def test_azure_timeout_preserves_unknown_billing_outcome():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx2.ReadTimeout("private provider payload", request=request)

    with pytest.raises(ProviderError) as result:
        invoke_azure(handler)
    assert result.value.code == "timeout"
    assert result.value.outcome_unknown
    assert len(calls) == 1


@pytest.mark.parametrize("bad_vectors", [False, True])
def test_embeddings_reorder_by_index_and_reject_wrong_dimensions(bad_vectors):
    model = CATALOG.select("azure-embedding-3-large", "embedding").model_copy(
        update={"dimensions": 2}
    )

    def handler(request):
        assert request.url.path == "/openai/v1/embeddings"
        assert json.loads(request.content)["dimensions"] == 2
        return httpx2.Response(
            200,
            json={
                "object": "list",
                "model": "text-embedding-3-large",
                "data": [
                    {"object": "embedding", "index": 1, "embedding": [0.3, 0.4]},
                    {
                        "object": "embedding",
                        "index": 0,
                        "embedding": [0.1] if bad_vectors else [0.1, 0.2],
                    },
                ],
                "usage": {"prompt_tokens": 5, "total_tokens": 5},
            },
        )

    async def run():
        async with AsyncOpenAI(
            api_key="synthetic",
            base_url="https://synthetic.openai.azure.com/openai/v1/",
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
            max_retries=0,
        ) as client:
            return await AzureEmbeddings(client, model).embed(("first", "second"))

    if bad_vectors:
        with pytest.raises(ProviderError, match="response_invalid"):
            asyncio.run(run())
    else:
        result = asyncio.run(run())
        assert result.vectors == ((0.1, 0.2), (0.3, 0.4))
        assert result.usage.input_tokens == 5


def aws_client():
    return boto3.client(
        "bedrock-runtime",
        region_name="ap-southeast-2",
        aws_access_key_id="synthetic",
        aws_secret_access_key="synthetic",
        config=Config(retries={"total_max_attempts": 1}, ignore_configured_endpoint_urls=True),
    )


@pytest.mark.parametrize("model_id", ["bedrock-nova-micro", "bedrock-nova-lite"])
@pytest.mark.parametrize(
    "reason,outcome",
    [("end_turn", "completed"), ("max_tokens", "truncated"), ("content_filtered", "blocked")],
)
def test_bedrock_wire_contract_and_completion_states(model_id, reason, outcome):
    model = CATALOG.select(model_id, "generation")
    client = aws_client()
    try:
        with Stubber(client) as stub:
            stub.add_response(
                "converse",
                {
                    "output": {
                        "message": {"role": "assistant", "content": [{"text": "synthetic answer"}]}
                    },
                    "stopReason": reason,
                    "usage": {"inputTokens": 9, "outputTokens": 4, "totalTokens": 13},
                    "metrics": {"latencyMs": 1},
                    "ResponseMetadata": {"RequestId": "aws-123"},
                },
                {
                    "modelId": model.target,
                    "system": [{"text": REQUEST.system}],
                    "messages": [{"role": "user", "content": [{"text": "private question"}]}],
                    "inferenceConfig": {"maxTokens": 1024},
                },
            )
            result = asyncio.run(BedrockGeneration(client, model).generate(REQUEST))
            assert result.outcome == outcome
            assert result.text == ("" if outcome == "blocked" else "synthetic answer")
            assert result.usage.input_tokens == 9
            assert result.reported_model is None
            assert result.provider_request_id == "aws-123"
            stub.assert_no_pending_responses()
    finally:
        client.close()


def test_bedrock_failure_redacts_provider_message():
    client = aws_client()
    try:
        with Stubber(client) as stub:
            stub.add_client_error(
                "converse",
                service_error_code="AccessDeniedException",
                service_message="secret account and document",
                http_status_code=403,
            )
            with pytest.raises(ProviderError) as result:
                asyncio.run(
                    BedrockGeneration(
                        client, CATALOG.select("bedrock-nova-micro", "generation")
                    ).generate(REQUEST)
                )
            assert result.value.code == "access_denied"
            assert "secret" not in str(result.value)
    finally:
        client.close()


def test_catalog_rejects_duplicates_disabled_defaults_and_wrong_kinds():
    raw = CATALOG.model_dump()
    for mutate in (
        lambda data: data["models"].append(data["models"][0]),
        lambda data: data["models"][0].update(enabled=False),
        lambda data: data.update(default_generation="azure-embedding-3-large"),
    ):
        data = deepcopy(raw)
        data["models"] = list(data["models"])
        mutate(data)
        with pytest.raises(ValidationError):
            Catalog.model_validate(data)
    with pytest.raises(ConfigurationError):
        CATALOG.select("azure-embedding-3-large", "generation")


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://example.org/openai/v1/",
        "https://synthetic.services.ai.azure.com/api/projects/test",
        "https://synthetic.openai.azure.com/openai/v1/?api-key=secret",
        "http://synthetic.openai.azure.com/openai/v1/",
        "https://user:secret@synthetic.openai.azure.com/openai/v1/",
    ],
)
def test_invalid_endpoints_rejected(endpoint):
    with pytest.raises(ValidationError):
        ModelSettings(_env_file=None, azure_base_url=endpoint)


def test_settings_errors_do_not_disclose_secrets(monkeypatch):
    monkeypatch.setenv("AI_AZURE_BASE_URL", "https://secret-credential.invalid")
    with pytest.raises(ConfigurationError) as result:
        load_model_settings(env_file=None)
    assert "secret-credential" not in str(result.value)


def test_disabled_provider_and_unknown_selection_never_fall_back():
    async def run():
        async with ModelRuntime(
            ModelSettings(_env_file=None, azure_enabled=False, bedrock_enabled=False)
        ) as runtime:
            for model_id in ("azure-gpt-54-mini", "bedrock-nova-lite", "unknown"):
                with pytest.raises(ConfigurationError):
                    await runtime.generate(REQUEST, model_id=model_id)
        with pytest.raises(ConfigurationError, match="closed"):
            await runtime.generate(REQUEST)

    asyncio.run(run())
