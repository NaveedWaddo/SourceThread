"""Index identity changes when embedding space or lexical format changes."""

import hashlib
import json
from dataclasses import dataclass

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from sourcethread.ai.catalog import Catalog
from sourcethread.ai.settings import ModelSettings
from sourcethread.core.config import BACKEND_ROOT, ConfigurationError
from sourcethread.indexing.lexical import FORMAT


class IndexSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="INDEX_",
        env_file=BACKEND_ROOT / ".env",
        extra="ignore",
        hide_input_in_errors=True,
    )
    # This first deployment deliberately permits only a loopback Chroma server.
    chroma_port: int = Field(default=8001, ge=1, le=65535)
    max_passages: int = Field(default=5000, ge=1, le=10000)


@dataclass(frozen=True)
class Profile:
    model_id: str
    dimensions: int
    fingerprint: str


def profile(catalog: Catalog, settings: ModelSettings) -> Profile:
    model = catalog.select(catalog.default_embedding, "embedding")
    if settings.azure_base_url is None or model.dimensions is None:
        raise ConfigurationError("Indexing requires an Azure endpoint and embedding dimensions")
    identity = {
        "format": FORMAT,
        "vector_format": "chroma-cosine-v1",
        "endpoint": settings.azure_base_url,
        "provider": model.provider,
        "target": model.target,
        "version": model.version,
        "dimensions": model.dimensions,
    }
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    return Profile(model.id, model.dimensions, digest)
