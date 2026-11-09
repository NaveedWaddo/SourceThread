"""Validated settings with a deterministic local dotenv location."""

from pathlib import Path
from typing import Literal

from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[3]


class ConfigurationError(RuntimeError):
    """A configuration error safe to display during process startup."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        # Error values may contain credentials accidentally pasted into a setting.
        fields = sorted(
            {
                str(item["loc"][0]).upper()
                for item in error.errors(include_input=False, include_context=False)
                if item["loc"]
            }
        )
        raise ConfigurationError(
            f"Invalid configuration: {', '.join(fields)}. "
            "Check environment variables and apps/backend/.env.example."
        ) from None
