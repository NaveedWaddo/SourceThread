"""Fast tests never use the developer's database credentials."""

import pytest

TEST_DATABASE_URL = "postgresql+psycopg://test:synthetic-password@127.0.0.1:9/test"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LOG_LEVEL", "INFO")
