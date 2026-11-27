# SourceThread

A private conversational knowledge workspace for investigating documents and web pages, comparing sources, and producing answers and reports with verifiable evidence.

Private collections support text files, text-based PDFs, and public web pages. Follow the [local setup](docs/development/local-development.md#sign-in-to-private-collections), start the ingestion worker, then add a source and search its passages.

## Run locally

After the first-time setup below, start the frontend, API, storage and all workers from PowerShell with:

```powershell
.\dev.ps1 -AllowPaidModels
```

This installs locked dependencies, applies local migrations, initializes checkpoints and starts the application. Queued indexing/questions can incur Azure charges. Ctrl+C stops its application processes; storage containers stay running. Use `.\dev.ps1 -Check` to check local configuration/ports without starting services or calling models. See the [single-command workflow](docs/development/local-development.md#single-command-development-windows) for prerequisites and logs.

Follow the [local development guide](docs/development/local-development.md) for pinned tools, installation, startup, checks, and troubleshooting. The frontend runs at `http://localhost:3000`; API liveness is at `http://127.0.0.1:8000/api/v1/health/live`. In development, `/dev/connection` checks API/database readiness through the web origin.

New contributors should start with that guide, then use the [frontend README](apps/web/README.md) or [backend README](apps/backend/README.md) for component commands and code locations. The backend now requires `DATABASE_URL`; the guide covers the isolated Compose database and explicit migrations. The frontend can still run independently.

After installing the pinned tools and dependencies, run these checks from the repository root:

```sh
pnpm --dir apps/web check
uv run --project apps/backend --locked python apps/backend/scripts/check.py
```

Real-database checks are separate: `uv run --project apps/backend --locked python apps/backend/scripts/check_database.py`. Add `--restart-service` only when a brief stop/start of the project database is acceptable; the guide explains test isolation and prerequisites.

Frontend HTTP checks: `pnpm --dir apps/web check:http` exercises a real Next.js production route with controlled upstream responses. Add `--real-api` after database/backend setup to verify the real path and recovery; it starts/stops only its own web/API processes. See the guide for the separate owner UI checklist.

These commands are also intended for CI when introduced in S1-05. For contribution review and remote publication, follow the [Git workflow](docs/delivery/git-workflow.md).

## Read in order

1. [Product brief](docs/product/brief.md): audience, outcomes, confirmed decisions, and learning goals.
2. [High-level PRD](docs/product/prd.md): capabilities, acceptance signals, and open product decisions.
3. [User journeys](docs/product/user-journeys.md): proposed interactions and recovery paths.
4. [High-level architecture](docs/design/architecture.md): components, data ownership, request flows, alternatives, and failure handling.
5. [Architecture decisions](docs/decisions/README.md): proposed choices and reconsideration criteria.
6. [Delivery roadmap](docs/delivery/roadmap.md): seven stages, small-task execution, and progress rules.
7. [Stage 1 tasks](docs/delivery/stages/01-foundation.md): authoritative progress and verification evidence. Use the [accepted foundation design](docs/design/foundation.md) for implementation contracts.
8. [Architecture experiments](docs/quality/architecture-experiments.md): comparison backlog for working implementations, primarily Stage 6.
9. [Git workflow](docs/delivery/git-workflow.md): focused commits, review, and history management.

## Engineering direction

Accepted foundation: Next.js/TypeScript/pnpm, Python/FastAPI/uv, PostgreSQL application storage, SQLAlchemy/Psycopg and Alembic, with host development processes and a dedicated database container. Exact targets and compatibility limits are in the foundation design. LangGraph and Chroma-based retrieval remain the project direction. Detailed worker scheduling, lexical retrieval, provider selection, hosting, and operating limits remain proposed or open as documented.

Learning follows: **understand → compare approaches → plan a small task → implement → verify → review and record**. Comparative benchmarks and optimization follow working implementations, primarily Stage 6; relevant correctness checks accompany every stage. Preserve the full product ambition while implementing coherent increments. See [AGENTS.md](AGENTS.md) for collaboration expectations.
