# ADR-004: Foundation toolchain and development contracts

Date accepted: 9 November 2026

Status: Accepted. S1-02 application and S1-03 local database compatibility evidence is recorded in the Stage 1 tracker; later foundation integration/CI checks remain pending.

## Context and authorization

The owner approved the [S1-01 review proposal](../delivery/stages/01-01-foundation-review-plan.md) with “all good approved.” The accepted task finalizes foundation decisions and prepares S1-02; it does not authorize silently combining all foundation tasks into one implementation.

## Decision

- Keep one repository with separate `apps/web` and `apps/backend` dependency ownership, and future workers in the Python application.
- Use Next.js App Router, TypeScript, Tailwind and pnpm; use Python/FastAPI, Uvicorn, Pydantic Settings and uv with an isolated environment.
- Select Node 24.22.2, pnpm 12.18.0, Next.js 16.4.5, CPython 3.13.18 and uv 0.13.7 as the concrete initial version targets. Resolve compatible library graphs with actual manifests and lockfiles in the owning implementation task.
- Accept PostgreSQL for application authority, a dedicated PostgreSQL 18.6 development container, SQLAlchemy/Psycopg for access, and Alembic for explicit reviewed migrations.
- Run application processes on the development host and the project database in Compose. Preserve existing Anaconda/Python and PostgreSQL environments.
- Adopt the configuration, routing, health, migration, and command contracts in the [foundation design](../design/foundation.md).
- Use frontend ESLint/TypeScript/build checks and backend Ruff/mypy/pytest, with relevant checks during implementation and CI standardized in S1-05.

This accepts only the application-store subset of ADR-002. It does not accept its entire multi-store topology, choose the lexical implementation or checkpoint store, or settle ADR-001/ADR-003 scheduling and deployment details.

## Alternatives and reasoning

Separate repositories add coordination to a single product. A root build orchestrator has no demonstrated need with one frontend and one backend. npm and React/Vite remain viable; the chosen frontend tools preserve the reviewed direction and current developer workflow.

Explicit uv-managed Python avoids relying on the differing Anaconda and launcher defaults observed on this machine. All-container development is an alternative but introduces more hot-reload/debugging setup now. A dedicated database container separates product state from the already-running native database.

PostgreSQL fits related ownership, lifecycle, quota, run, and result records. MongoDB could implement those operations but would require a deliberately different model; no benchmark establishes a database speed winner. Direct Psycopg/raw SQL migrations are valid alternatives; SQLAlchemy and Alembic provide a consistent schema and transaction workflow while still permitting explicit SQL.

## Evidence and limitations

Update, 10 November 2026: S1-03 verified the selected PostgreSQL image and real database lifecycle with SQLAlchemy 2.1.8, Psycopg 3.3.8, and Alembic 1.20.1. The app/schema/migration ownership contract is unchanged. Windows startup now explicitly selects a Psycopg-compatible selector event loop. See [Stage 1 evidence](../delivery/stages/01-foundation.md) for exact checks and the [setup guide](../development/local-development.md) for commands. S1-03 is awaiting review/commit; this is local evidence, not a deployment or benchmark.

The original S1-01 evidence established direction and version availability only; Docker was unavailable during that discovery. It did not establish runtime behavior. Subsequent implementation evidence above supersedes that environment observation; browser integration and CI remain separate tasks.

## Consequences and reconsideration

Commit separate lockfiles; record tool versions; keep migration ownership distinct from future engine-managed tables. Maintain one foundation document as the current contract rather than treating the historical review draft as current configuration.

Reconsider a specific choice on an observed compatibility failure, a changed product requirement, or an evidenced operating limitation. Explain corrections and update the relevant pins/ADR. Do not treat a routine patch update as reopening the whole architecture or silently replace accepted tools without explanation.
