# SourceThread

A private conversational knowledge workspace for investigating documents and web pages, comparing sources, and producing answers and reports with verifiable evidence.

**Status:** S1-02 is complete: frontend/API skeletons are committed and locally verified, and the owner authorized integration. S1-03 planning is next. Owner manual checks remain pending; there is no deployed product, database integration, or AI behavior yet.

## Run locally

Follow the [local development guide](docs/development/local-development.md) for pinned tools, installation, startup, checks, and troubleshooting. The frontend runs at `http://localhost:3000`; API liveness is at `http://127.0.0.1:8000/api/v1/health/live`. They run independently in this task; browser-to-API integration belongs to S1-04.

New contributors should start with that guide, then use the [frontend README](apps/web/README.md) or [backend README](apps/backend/README.md) for component commands and code locations. PostgreSQL setup is planned for S1-03; no project database is needed or configured yet.

After installing the pinned tools and dependencies, run these checks from the repository root:

```sh
pnpm --dir apps/web check
uv run --project apps/backend --locked python apps/backend/scripts/check.py
```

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
