"""Offline configuration inspection: python -m sourcethread.ai (never calls a provider)."""

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.settings import load_model_settings
from sourcethread.core.config import ConfigurationError


def main() -> int:
    try:
        settings = load_model_settings()
        catalog = load_catalog()
    except ConfigurationError as error:
        print(str(error))
        return 1
    print("Local configuration only; credentials and live model access are NOT checked.")
    enabled = {"azure_openai": settings.azure_enabled, "bedrock": settings.bedrock_enabled}
    for entry in catalog.models:
        state = "configured" if entry.enabled and enabled[entry.provider] else "disabled"
        print(f"{entry.id}: {entry.kind}, {entry.provider}, {state}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
