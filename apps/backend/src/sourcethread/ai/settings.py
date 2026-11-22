"""Optional provider configuration, loaded only by model consumers."""

from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from sourcethread.core.config import BACKEND_ROOT, ConfigurationError


class ModelSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AI_",
        env_file=BACKEND_ROOT / ".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    azure_enabled: bool = False
    azure_base_url: str | None = None
    azure_api_key: SecretStr | None = None
    bedrock_enabled: bool = False
    aws_region: str = Field(default="ap-southeast-2", pattern=r"^[a-z]{2}(-[a-z]+)+-\d+$")
    aws_profile: str | None = None
    timeout_seconds: float = Field(default=30, ge=1, le=120)

    @field_validator("azure_base_url")
    @classmethod
    def validate_azure_endpoint(cls, value: str | None) -> str | None:
        if value is None:
            return None
        url = urlsplit(value)
        host = url.hostname or ""
        if (
            url.scheme != "https"
            or not host.endswith((".openai.azure.com", ".services.ai.azure.com"))
            or url.username is not None
            or url.password is not None
            or url.port not in (None, 443)
            or url.query
            or url.fragment
            or url.path.rstrip("/") != "/openai/v1"
        ):
            raise ValueError("Use an Azure HTTPS resource endpoint ending in /openai/v1/")
        return value.rstrip("/") + "/"

    @model_validator(mode="after")
    def require_enabled_credentials(self) -> "ModelSettings":
        if self.azure_enabled and (
            not self.azure_base_url
            or self.azure_api_key is None
            or not self.azure_api_key.get_secret_value().strip()
        ):
            raise ValueError("Azure requires AI_AZURE_BASE_URL and AI_AZURE_API_KEY")
        return self


def load_model_settings(*, env_file: Path | None = BACKEND_ROOT / ".env") -> ModelSettings:
    try:
        return ModelSettings(_env_file=env_file)
    except ValidationError:
        raise ConfigurationError(
            "Invalid AI configuration; check AI_* settings in apps/backend/.env.example"
        ) from None
