"""Version-controlled routing metadata. Targets are operator-controlled, never user URLs."""

from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError, model_validator

from sourcethread.ai.contracts import Provider, ValueModel
from sourcethread.core.config import ConfigurationError

CATALOG_PATH = Path(__file__).with_name("models.json")


class ModelEntry(ValueModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]+$")
    name: str = Field(min_length=1)
    provider: Provider
    kind: Literal["generation", "embedding"]
    target: str = Field(min_length=1)
    version: str = Field(min_length=1)
    enabled: bool = True
    # Application limits, not claims about the provider's maximum context/output capacity.
    max_output_tokens: int = Field(default=4096, ge=1, le=4096)
    dimensions: int | None = Field(default=None, ge=1, le=3072)

    @model_validator(mode="after")
    def supported_kind(self) -> "ModelEntry":
        if self.kind == "embedding":
            if self.provider != "azure_openai" or self.dimensions is None:
                raise ValueError("Embedding entries require Azure and dimensions")
        elif self.dimensions is not None:
            raise ValueError("Generation entries cannot specify embedding dimensions")
        return self


class Catalog(ValueModel):
    default_generation: str
    default_embedding: str
    models: tuple[ModelEntry, ...]

    @model_validator(mode="after")
    def valid_entries(self) -> "Catalog":
        entries = {entry.id: entry for entry in self.models}
        if len(entries) != len(self.models):
            raise ValueError("Duplicate model IDs")
        for model_id, kind in (
            (self.default_generation, "generation"),
            (self.default_embedding, "embedding"),
        ):
            entry = entries.get(model_id)
            if entry is None or entry.kind != kind or not entry.enabled:
                raise ValueError("Defaults must identify enabled models of the correct kind")
        return self

    def select(self, model_id: str, kind: Literal["generation", "embedding"]) -> ModelEntry:
        for entry in self.models:
            if entry.id == model_id and entry.enabled and entry.kind == kind:
                return entry
        raise ConfigurationError("Unknown, disabled, or incompatible model selection")


def load_catalog(path: Path = CATALOG_PATH) -> Catalog:
    try:
        return Catalog.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError):
        raise ConfigurationError("Invalid model catalog; check ai/models.json") from None
