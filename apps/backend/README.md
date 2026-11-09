# SourceThread backend

FastAPI application in an installed Python `src` package. Current behavior covers validated settings, liveness, request IDs, and structured diagnostics. Database readiness, ingestion, and agents arrive in later tasks.

Use the [shared setup guide](../../docs/development/local-development.md) for pinned tools and configuration. Commands below run from the **repository root**.

```sh
uv sync --project apps/backend --locked
uv run --project apps/backend uvicorn sourcethread.main:app --reload --reload-dir apps/backend/src --host 127.0.0.1 --port 8000 --no-access-log
```

Stop with Ctrl+C. No database or provider credentials are needed yet. Optional settings belong in `apps/backend/.env`; use `.env.example` as the reference. Liveness is `GET http://127.0.0.1:8000/api/v1/health/live`; interactive development API documentation is at `/docs`.

## Verification

```sh
uv run --project apps/backend --locked python apps/backend/scripts/check.py
```

From inside `apps/backend`, use `uv run --locked python scripts/check.py` instead. The runner resolves its working directory from its own file and uses the uv-selected Python interpreter. It requires no Node installation or additional task-runner package.

| Check | What it checks |
| --- | --- |
| Ruff lint | Python code rules and common mistakes |
| Ruff format check | Consistent formatting without rewriting source |
| mypy | Static types in application code and the check runner |
| pytest | Implemented behavior, including configuration, health, request IDs, and safe error responses |

Checks run sequentially and stop with a nonzero exit code on the first failure. This same command can become a CI job after locked dependency installation. Caches are generated normally. The [shared guide](../../docs/development/local-development.md#5-run-checks) lists individual diagnostic commands. Tests need neither a running API server nor a model provider.

## Where to work

- `src/sourcethread/main.py`: application construction and ASGI entry point.
- `src/sourcethread/api/`: HTTP routes.
- `src/sourcethread/core/`: configuration and request diagnostics.
- `tests/`: behavior checks.
- `scripts/check.py`: local/CI verification entry point.
- `pyproject.toml` and `uv.lock`: dependencies and tool configuration.

PostgreSQL, SQLAlchemy/Psycopg, Alembic, and readiness are planned for S1-03. Do not connect to an unrelated local database to fill that gap. See the [Git workflow](../../docs/delivery/git-workflow.md) for review and publication.
