import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from sourcethread.core.config import BACKEND_ROOT, ConfigurationError, Settings, load_settings


@pytest.fixture(autouse=True)
def clean_settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)


def test_defaults_do_not_require_credentials() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_env == "development"
    assert settings.log_level == "INFO"


def test_process_environment_overrides_dotenv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dotenv = tmp_path / ".env"
    dotenv.write_text("APP_ENV=staging\nLOG_LEVEL=warning\n", encoding="utf-8")
    monkeypatch.setenv("APP_ENV", "test")
    settings = Settings(_env_file=dotenv)
    assert settings.app_env == "test"
    assert settings.log_level == "WARNING"


def test_dotenv_location_is_independent_of_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".env").write_text("APP_ENV=invalid-unrelated-value\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert Path(Settings.model_config["env_file"]) == BACKEND_ROOT / ".env"
    # The unrelated .env in the current directory must never be loaded.
    assert load_settings().app_env in {"development", "test", "staging", "production"}


@pytest.mark.parametrize("field", ["APP_ENV", "LOG_LEVEL"])
def test_invalid_settings_are_actionable_and_redacted(
    field: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "postgresql://someone:do-not-print-this@localhost/private"
    monkeypatch.setenv(field, secret)
    with pytest.raises(ConfigurationError) as result:
        load_settings()
    assert field in str(result.value)
    assert ".env.example" in str(result.value)
    assert secret not in str(result.value)


def test_invalid_startup_exits_without_printing_input(tmp_path: Path) -> None:
    secret = "a-secret-that-must-not-appear"
    result = subprocess.run(
        [sys.executable, "-c", "import sourcethread.main"],
        cwd=tmp_path,
        env={**os.environ, "APP_ENV": secret},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "Invalid configuration: APP_ENV" in result.stderr
    assert secret not in result.stdout + result.stderr


def test_invalid_log_level_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(log_level="quiet", _env_file=None)
