"""Validated settings with a deterministic local dotenv location."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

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
    database_url: SecretStr
    daily_question_limit: int = Field(default=5, ge=1, le=10000)

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
            valid = (
                url.drivername == "postgresql+psycopg"
                and bool(url.host and url.username and url.password and url.database)
                and (url.port is None or 1 <= url.port <= 65535)
            )
        except (ArgumentError, ValueError, TypeError):
            valid = False
        if not valid:
            raise ValueError("Use a complete postgresql+psycopg URL")
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value


def load_settings(*, env_file: Path | None = BACKEND_ROOT / ".env") -> Settings:
    try:
        return Settings(_env_file=env_file)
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
