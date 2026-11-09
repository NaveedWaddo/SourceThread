# SourceThread

A private conversational knowledge workspace for investigating documents and web pages, comparing sources, and producing answers and reports with verifiable evidence.

**Status:** S1-01 foundation design accepted and complete; S1-02 scaffolding is Ready. There is no runnable application or deployment yet.

## Read in order

1. [Product brief](docs/product/brief.md): audience, outcomes, confirmed decisions, and learning goals.
2. [High-level PRD](docs/product/prd.md): capabilities, acceptance signals, and open product decisions.
3. [User journeys](docs/product/user-journeys.md): proposed interactions and recovery paths.
4. [High-level architecture](docs/design/architecture.md): components, data ownership, request flows, alternatives, and failure handling.
5. [Architecture decisions](docs/decisions/README.md): proposed choices and reconsideration criteria.
6. [Delivery roadmap](docs/delivery/roadmap.md): seven stages, small-task execution, and progress rules.
7. [Stage 1 tasks](docs/delivery/stages/01-foundation.md): progress and completion evidence; S1-02 is next. Use the [accepted foundation design](docs/design/foundation.md) for implementation contracts.
8. [Architecture experiments](docs/quality/architecture-experiments.md): comparison backlog for working implementations, primarily Stage 6.
9. [Git workflow](docs/delivery/git-workflow.md): focused commits, review, and history management.

## Engineering direction

Accepted foundation: Next.js/TypeScript/pnpm, Python/FastAPI/uv, PostgreSQL application storage, SQLAlchemy/Psycopg and Alembic, with host development processes and a dedicated database container. Exact targets and compatibility limits are in the foundation design. LangGraph and Chroma-based retrieval remain the project direction. Detailed worker scheduling, lexical retrieval, provider selection, hosting, and operating limits remain proposed or open as documented.

Learning follows: **understand → compare approaches → plan a small task → implement → verify → review and record**. Comparative benchmarks and optimization follow working implementations, primarily Stage 6; relevant correctness checks accompany every stage. Preserve the full product ambition while implementing coherent increments. See [AGENTS.md](AGENTS.md) for collaboration expectations.
