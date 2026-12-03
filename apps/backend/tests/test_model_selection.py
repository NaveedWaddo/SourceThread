"""Eligibility is catalog/provider configuration, not a remote health probe."""

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.settings import ModelSettings
from sourcethread.api.models import eligible


def test_generation_choices_exclude_embeddings_disabled_entries_and_disabled_providers():
    catalog = load_catalog()
    settings = ModelSettings(_env_file=None, azure_enabled=False, bedrock_enabled=True)
    assert [model.id for model in eligible(catalog, settings)] == [
        "bedrock-nova-micro",
        "bedrock-nova-lite",
    ]
    disabled = catalog.model_copy(
        update={
            "models": tuple(
                entry.model_copy(update={"enabled": False})
                if entry.id == "bedrock-nova-micro"
                else entry
                for entry in catalog.models
            )
        }
    )
    assert [model.id for model in eligible(disabled, settings)] == ["bedrock-nova-lite"]
