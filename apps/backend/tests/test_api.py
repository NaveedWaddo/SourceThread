import io
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from fastapi.testclient import TestClient

from sourcethread.application import create_app
from sourcethread.core.config import Settings
from sourcethread.core.request_logging import RequestFormatter
from sourcethread.db.runtime import Readiness


def test_liveness_works_without_database_or_provider() -> None:
    with TestClient(create_app(Settings(app_env="test", _env_file=None))) as client:
        response = client.get("/api/v1/health/live")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "service": "sourcethread-api"}
        assert response.headers["cache-control"] == "no-store"
        assert UUID(response.headers["x-request-id"]).version == 4


def test_request_ids_are_generated_per_request_and_correlate_with_safe_logs() -> None:
    output = io.StringIO()
    logger = logging.Logger("test.requests", logging.INFO)
    handler = logging.StreamHandler(output)
    handler.setFormatter(RequestFormatter())
    logger.addHandler(handler)

    app = create_app(Settings(app_env="test", _env_file=None), request_logger=logger)
    with TestClient(app) as client:
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(
                executor.map(
                    lambda _: client.get(
                        "/api/v1/health/live?token=private-query",
                        headers={"X-Request-ID": "untrusted-id", "Authorization": "secret-token"},
                    ),
                    range(8),
                )
            )
        missing = client.get("/private-user-path?token=private-query")

    ids = {response.headers["x-request-id"] for response in responses}
    assert len(ids) == 8
    assert all(UUID(request_id).version == 4 for request_id in ids)
    records = [json.loads(line) for line in output.getvalue().splitlines()]
    assert ids == {record["request_id"] for record in records if record["status_code"] == 200}
    assert missing.headers["x-request-id"] in {record["request_id"] for record in records}
    assert records[-1]["route"] == "unmatched"
    assert all(record["duration_ms"] >= 0 for record in records)
    for private_value in ("private-query", "secret-token", "untrusted-id", "private-user-path"):
        assert private_value not in output.getvalue()


def test_unhandled_error_has_safe_body_and_correlated_log() -> None:
    output = io.StringIO()
    logger = logging.Logger("test.failure", logging.INFO)
    handler = logging.StreamHandler(output)
    handler.setFormatter(RequestFormatter())
    logger.addHandler(handler)
    app = create_app(Settings(app_env="test", _env_file=None), request_logger=logger)

    @app.get("/failure")
    async def failure() -> None:
        raise RuntimeError("private-provider-key")

    with TestClient(app) as client:
        response = client.get("/failure")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    record = json.loads(output.getvalue())
    assert record["event"] == "request_failed"
    assert record["request_id"] == response.headers["x-request-id"]
    assert "private-provider-key" not in response.text + output.getvalue()


def test_factory_keeps_configuration_per_application() -> None:
    development = create_app(Settings(app_env="development", _env_file=None))
    production = create_app(Settings(app_env="production", _env_file=None))
    assert development.state.settings.app_env == "development"
    assert production.state.settings.app_env == "production"
    with TestClient(production) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/api/v1/health/live").status_code == 200


def test_readiness_reports_recovery_without_restarting_and_does_not_change_liveness() -> None:
    state = Readiness("unavailable")

    async def probe() -> Readiness:
        return state

    app = create_app(Settings(_env_file=None), readiness_probe=probe)
    with TestClient(app) as client:
        for state in (
            Readiness("unavailable"),
            Readiness("ok", "missing"),
            Readiness("ok", "revision_mismatch"),
            Readiness("ok", "ok"),
        ):
            response = client.get("/api/v1/health/ready")
            assert response.status_code == (200 if state.ready else 503)
            assert response.json() == state.body()
            assert response.headers["cache-control"] == "no-store"
            assert UUID(response.headers["x-request-id"]).version == 4
            assert client.get("/api/v1/health/live").status_code == 200


def test_readiness_does_not_disguise_programming_errors() -> None:
    async def broken_probe() -> Readiness:
        raise ValueError("private-diagnostic-value")

    with TestClient(create_app(Settings(_env_file=None), readiness_probe=broken_probe)) as client:
        result = client.get("/api/v1/health/ready")
        assert result.status_code == 500
        assert "private-diagnostic-value" not in result.text
