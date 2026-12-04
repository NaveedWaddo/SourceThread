# SourceThread backend

FastAPI application in an installed Python `src` package. Current behavior covers validated settings, liveness, PostgreSQL readiness, explicit migrations, request IDs, and structured diagnostics. Ingestion and agents arrive in later tasks.

Use the [shared setup guide](../../docs/development/local-development.md) for pinned tools and configuration. Commands below run from the **repository root**.

```sh
uv sync --project apps/backend --locked
uv run --project apps/backend uvicorn sourcethread.main:app --reload --reload-dir apps/backend/src --host 127.0.0.1 --port 8000 --loop asyncio:SelectorEventLoop --no-access-log
```

On Windows, use `.\dev.ps1 -Service backend` from the repository root to select uv and run these steps automatically. This starts only the API; see the shared guide for storage, migrations and full-app startup with workers.

Stop with Ctrl+C. `DATABASE_URL` is required in `apps/backend/.env` or the process environment; provider credentials are not needed. Follow the shared guide to start PostgreSQL and apply migrations first. Missing/malformed settings prevent startup; an unavailable database makes `/api/v1/health/ready` return 503 while `/api/v1/health/live` remains 200. Development API documentation is at `/docs`. The explicit selector loop supports Psycopg's async Windows connections without changing global event-loop policy.

## Verification

```sh
uv run --project apps/backend --locked python apps/backend/scripts/check.py
```

From inside `apps/backend`, use `uv run --locked python scripts/check.py` instead. The runner resolves its working directory from its own file and uses the uv-selected Python interpreter. It requires no Node installation or additional task-runner package.

| Check | What it checks |
| --- | --- |
| Ruff lint | Python code rules and common mistakes |
| Ruff format check | Consistent formatting without rewriting source |
| mypy | Static types in application code, check scripts, and migrations |
| pytest | Isolated configuration, readiness, health, request IDs, cleanup, and error behavior |

Checks run sequentially and stop with a nonzero exit code on the first failure. This same command can become a CI job after locked dependency installation. Caches are generated normally. The [shared guide](../../docs/development/local-development.md#5-run-checks) lists individual diagnostic commands. Tests need neither a running API server nor a model provider.

Fast checks also need no running database. Run real PostgreSQL verification explicitly after starting the Compose service:

```sh
uv run --project apps/backend --locked python apps/backend/scripts/check_database.py
# Includes a brief stop/start of only sourcethread/db; coordinate with active local work:
uv run --project apps/backend --locked python apps/backend/scripts/check_database.py --restart-service
```

The runner verifies a local Docker context and project container, derives its connection from Compose, creates a unique disposable database, and cleans up only that database. It does not accept an arbitrary backend `DATABASE_URL` as a test target. Missing prerequisites fail the command. No development-volume deletion or reset is performed.

## Where to work

- `src/sourcethread/application.py`: import-safe application factory and database lifecycle.
- `src/sourcethread/main.py`: ASGI entry point and startup configuration validation.
- `src/sourcethread/db/`: engine/session ownership, bounded readiness, and migration metadata.
- `migrations/`, `alembic.ini`: reviewed schema changes; run explicitly, never at API startup.
- `src/sourcethread/api/`: HTTP routes.
- `src/sourcethread/core/`: configuration and request diagnostics.
- `tests/`: behavior checks.
- `scripts/check.py`: local/CI verification entry point.
- `pyproject.toml` and `uv.lock`: dependencies and tool configuration.

The first migration creates the `app` namespace only; product tables and checkpoint integration come later. See the [Git workflow](../../docs/delivery/git-workflow.md) for review and publication.
