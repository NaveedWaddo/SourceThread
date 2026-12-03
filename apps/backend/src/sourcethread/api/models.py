"""Public model choices contain labels, not deployment targets or credentials."""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from sourcethread.ai.catalog import Catalog, ModelEntry, load_catalog
from sourcethread.ai.contracts import Provider
from sourcethread.ai.settings import ModelSettings, load_model_settings
from sourcethread.api.accounts import Owner
from sourcethread.core.config import ConfigurationError

router = APIRouter(prefix="/api/v1", tags=["models"])


class ModelChoice(BaseModel):
    id: str
    name: str
    provider: Provider


class ModelMenu(BaseModel):
    items: list[ModelChoice]
    default_id: str | None


def eligible(catalog: Catalog, settings: ModelSettings) -> list[ModelEntry]:
    enabled = {"azure_openai": settings.azure_enabled, "bedrock": settings.bedrock_enabled}
    return [
        entry
        for entry in catalog.models
        if entry.enabled and entry.kind == "generation" and enabled[entry.provider]
    ]


def configured_models() -> tuple[Catalog, list[ModelEntry]]:
    try:
        catalog = load_catalog()
        return catalog, eligible(catalog, load_model_settings())
    except ConfigurationError:
        raise HTTPException(503, "Model configuration is unavailable.") from None


@router.get("/models")
def list_models(owner: Owner, response: Response) -> ModelMenu:
    response.headers["Cache-Control"] = "private, no-store"
    catalog, entries = configured_models()
    return ModelMenu(
        items=[
            ModelChoice(id=entry.id, name=entry.name, provider=entry.provider) for entry in entries
        ],
        default_id=catalog.default_generation
        if any(entry.id == catalog.default_generation for entry in entries)
        else None,
    )
