"""Model clients owned by one worker scope. No inference occurs during construction."""

import asyncio
from types import TracebackType
from typing import TYPE_CHECKING

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError
from openai import AsyncOpenAI

from sourcethread.ai.azure import AzureEmbeddings, AzureGeneration
from sourcethread.ai.bedrock import BedrockGeneration, bedrock_error
from sourcethread.ai.catalog import Catalog, load_catalog
from sourcethread.ai.contracts import (
    EmbeddingResult,
    GenerationAdapter,
    GenerationRequest,
    GenerationResult,
)
from sourcethread.ai.settings import ModelSettings
from sourcethread.core.config import ConfigurationError

if TYPE_CHECKING:
    from mypy_boto3_bedrock_runtime import BedrockRuntimeClient


class ModelRuntime:
    """Use async with; await all calls before closing. Only explicit calls incur inference."""

    def __init__(self, settings: ModelSettings, catalog: Catalog | None = None) -> None:
        self.settings = settings
        self.catalog = catalog if catalog is not None else load_catalog()
        self._azure: AsyncOpenAI | None = None
        self._bedrock: BedrockRuntimeClient | None = None
        self._bedrock_lock = asyncio.Lock()
        self._closed = False

    async def __aenter__(self) -> "ModelRuntime":
        self._check_open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._closed = True
        try:
            if self._azure is not None:
                await self._azure.close()
        finally:
            if self._bedrock is not None:
                self._bedrock.close()

    def _check_open(self) -> None:
        if self._closed:
            raise ConfigurationError("Model runtime is closed")

    def _azure_client(self) -> AsyncOpenAI:
        self._check_open()
        if not self.settings.azure_enabled:
            raise ConfigurationError("Azure model access is disabled")
        if self._azure is None:
            key = self.settings.azure_api_key
            if key is None or self.settings.azure_base_url is None:
                raise ConfigurationError("Azure model credentials are missing")
            self._azure = AsyncOpenAI(
                api_key=key.get_secret_value(),
                base_url=self.settings.azure_base_url,
                timeout=self.settings.timeout_seconds,
                max_retries=0,
            )
        return self._azure

    def _create_bedrock_client(self) -> "BedrockRuntimeClient":
        try:
            # Standard AWS credential chain: SSO/profile locally, workload roles when deployed.
            session = boto3.Session(
                profile_name=self.settings.aws_profile,
                region_name=self.settings.aws_region,
            )
            return session.client(
                "bedrock-runtime",
                config=Config(
                    connect_timeout=5,
                    read_timeout=self.settings.timeout_seconds,
                    retries={"total_max_attempts": 1, "mode": "standard"},
                ),
            )
        except BotoCoreError as error:
            raise bedrock_error(error) from None

    async def generate(
        self, request: GenerationRequest, *, model_id: str | None = None
    ) -> GenerationResult:
        self._check_open()
        entry = self.catalog.select(model_id or self.catalog.default_generation, "generation")
        if request.max_output_tokens > entry.max_output_tokens:
            raise ValueError("Requested output exceeds the configured model limit")
        adapter: GenerationAdapter
        if entry.provider == "azure_openai":
            adapter = AzureGeneration(self._azure_client(), entry)
        else:
            if not self.settings.bedrock_enabled:
                raise ConfigurationError("Bedrock model access is disabled")
            async with self._bedrock_lock:
                if self._bedrock is None:
                    self._bedrock = await asyncio.to_thread(self._create_bedrock_client)
            adapter = BedrockGeneration(self._bedrock, entry)
        return await adapter.generate(request)

    async def embed(
        self, texts: tuple[str, ...], *, model_id: str | None = None
    ) -> EmbeddingResult:
        self._check_open()
        entry = self.catalog.select(model_id or self.catalog.default_embedding, "embedding")
        return await AzureEmbeddings(self._azure_client(), entry).embed(texts)
