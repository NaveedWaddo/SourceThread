# SourceThread

A private conversational knowledge workspace for investigating documents and web pages, comparing sources, and producing answers and reports with verifiable evidence.

**Status:** Product definition, proposed architecture, and progressive delivery plan. Stage 1 is planned; there is no runnable application or deployment yet.

## Read in order

1. [Product brief](docs/product/brief.md): audience, outcomes, confirmed decisions, and learning goals.
2. [High-level PRD](docs/product/prd.md): capabilities, acceptance signals, and open product decisions.
3. [User journeys](docs/product/user-journeys.md): proposed interactions and recovery paths.
4. [High-level architecture](docs/design/architecture.md): components, data ownership, request flows, alternatives, and failure handling.
5. [Architecture decisions](docs/decisions/README.md): proposed choices and reconsideration criteria.
6. [Delivery roadmap](docs/delivery/roadmap.md): seven stages, small-task execution, and progress rules.
7. [Stage 1 tasks](docs/delivery/stages/01-foundation.md): the initial foundation breakdown; S1-01 is next.
8. [Architecture experiments](docs/quality/architecture-experiments.md): comparison backlog for working implementations, primarily Stage 6.
9. [Git workflow](docs/delivery/git-workflow.md): focused commits, review, and history management.

## Engineering direction

Python/FastAPI and LangGraph, with Chroma-based retrieval exploration. The proposed design separates API, investigation workers, and ingestion workers within one modular application. PostgreSQL application storage, the lexical index implementation, providers, hosting, and operational sizing remain recommendations or open decisions as documented.

Learning follows: **understand → compare approaches → plan a small task → implement → verify → review and record**. Comparative benchmarks and optimization follow working implementations, primarily Stage 6; relevant correctness checks accompany every stage. Preserve the full product ambition while implementing coherent increments. See [AGENTS.md](AGENTS.md) for collaboration expectations.
