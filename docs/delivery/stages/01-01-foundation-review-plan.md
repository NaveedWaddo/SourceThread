# S1-01 — Foundation Plan for Review

Date: 9 November 2026

Status: Approved by the owner on 9 November 2026; retained as the historical review proposal. The [accepted foundation design](../../design/foundation.md) and [ADR-004](../../decisions/0004-foundation-toolchain-and-development-contracts.md) are authoritative for current choices. Wording below describes the original proposal and review boundary, not a remaining approval request. No application was scaffolded in this design task.

Task record: [Stage 1](01-foundation.md) · Context: [Architecture](../../design/architecture.md) · [Roadmap](../roadmap.md)

## 1. What this task should accomplish

S1-01 defines enough of the foundation that S1-02 can scaffold the application without guessing about repository boundaries, runtimes, configuration, commands, or health behavior.

The deliverable is a reviewed foundation design and explicit decision updates. S1-02 creates the frontend/backend skeleton; S1-03 adds local dependency and migration behavior; S1-04 connects the UI to the API; S1-05 establishes CI; S1-06 verifies reproducibility. This proposal describes those future interfaces so the tasks fit together; approving S1-01 does not silently execute all six tasks.

The owner requested review before implementation. Collect changes to this proposal, revise it, and wait for the owner's instruction to proceed. Drafting and committing this review document does not constitute accepting its choices or implementing the foundation.

## 2. Current evidence

Read-only inspection on 9 November 2026 found:

| Area | Observed state | Implication |
| --- | --- | --- |
| Repository | Documentation only; clean working tree before this plan; current branch `docs/architecture` | No application manifests or migrations to preserve or extend yet |
| Node.js | 22.14.0 | Existing runtime is available; proposed target selection remains a review decision |
| JavaScript managers | npm 10.9.2; pnpm 12.16.1 | Both are installed; do not assume installed versions are the project pins |
| Python on PATH | 3.13.5 from Anaconda | Bare `python` currently uses an existing environment outside the project |
| Python launcher | `py --list` lists Python 3.11 as its default | Different entry points select different interpreters |
| uv | 0.9.26 | Available to manage project dependencies and interpreter selection |
| Docker | CLI 29.3.1 and Compose v5.1.1 installed; engine query failed; Docker service stopped | Container startup has not been verified; it is a setup dependency for S1-03, not a blocker for this design |
| PostgreSQL | `psql` client 16.6; `postgresql-x64-16` service running | Existing database contents, connection settings, and server patch version were not inspected; do not repurpose that service |
| Git | 2.44.0.windows.1; local documentation history present | Preserve history; plan changes can be reviewed as a focused documentation commit |

No packages were installed, Docker was not started, no database connection was opened, and no global configuration was changed. Tool availability is evidence, not proof that the proposed application dependencies have been tested together.

## 3. Recommended choices and alternatives

| Decision | Recommendation | Alternatives and tradeoff |
| --- | --- | --- |
| Repository layout | One repository containing `apps/web` and `apps/backend`, with separate dependency ownership | Separate repositories add coordination for product-wide changes; a large build orchestrator adds little value at this size |
| Frontend | Next.js App Router with TypeScript; Tailwind for styling | React with Vite is sufficient for a client-only UI; Next.js preserves the existing direction and permits server-side integration. We should still keep business rules in the Python backend |
| Node runtime | Node 24 LTS line, with a verified current patch pinned during finalization | Node 22 is a viable supported line already installed; Node 26 is also listed as LTS. Choose 24 as a mature middle ground, not because newer or older is inherently faster |
| JavaScript dependencies | pnpm, exact package-manager version recorded, one frontend lockfile | npm is a reasonable simpler alternative. pnpm is already available; no throughput claim motivates the choice |
| Backend runtime | Standard CPython 3.13, managed explicitly for this project through uv | Python 3.12 is a compatibility fallback if a required library demonstrates a problem. Reusing Anaconda makes interpreter ownership less explicit for this application |
| Python dependencies | `pyproject.toml`, `uv.lock`, project `.venv`, and a pinned interpreter | pip plus a manually managed virtual environment works; Poetry is another project manager. uv combines the needed project workflow without requiring Conda for this backend |
| HTTP and settings | FastAPI/Uvicorn and validated Pydantic settings | A different framework is possible, but there is no new requirement justifying reopening the established FastAPI direction |
| Application database | PostgreSQL 18 line in a dedicated development container, using a reviewed stable image tag/digest | MongoDB remains technically viable; the rationale for relational authority is in ADR-002. Existing PostgreSQL 16 is not selected merely because it is installed |
| Database access | SQLAlchemy 2.x with Psycopg 3; async access for request/worker I/O, a deliberate sync migration path | Direct Psycopg exposes SQL more directly; SQLModel reduces some model boilerplate but adds another abstraction. SQLAlchemy gives us explicit transactions and a well-defined schema layer without forbidding raw SQL |
| Migrations | Alembic, versioned and manually reviewed | Raw SQL migrations are valid but require separate management conventions. Generated Alembic output is a starting point, not an approved migration |
| Development topology | Frontend/backend on the host; PostgreSQL in Docker Compose | All-in-container development improves environment uniformity but complicates initial hot reload and debugging. Native services alone depend more heavily on machine-specific state |
| Verification | Frontend ESLint, TypeScript and build; backend Ruff, mypy and pytest | Biome/Pyright are viable alternatives. Choose one set and explain what each check catches; do not install overlapping tools for the same job |

These choices are proposed defaults, not invitations to reopen every decision indefinitely. Review the consequential ones; settle patch versions and ordinary configuration details when finalizing the design. Use supported stable releases and lockfiles, not floating `latest` as a reproducibility policy. Confirm selected versions resolve together during S1-02 before describing the stack as runtime-tested.

Node's release page lists supported LTS lines; Next.js documents its minimum Node requirement and Windows support. Those facts establish a compatibility starting point, not a test of our future dependency set. [Node releases](https://nodejs.org/en/about/previous-releases), [Next.js installation](https://nextjs.org/docs/app/getting-started/installation)

uv documents project environments, lockfiles, interpreter discovery, and managed Python selection. We will use explicit project selection so Anaconda and the Python launcher default cannot silently choose the application's runtime. [uv project layout](https://docs.astral.sh/uv/concepts/projects/layout/), [uv Python versions](https://docs.astral.sh/uv/concepts/python-versions/)

PostgreSQL's support policy favors maintained releases and appropriate minor updates. The database/image choice must be pinned and verified, not inferred from a local `psql` version. [PostgreSQL version policy](https://www.postgresql.org/support/versioning/)

## 4. Proposed repository shape

The following is a target shape across Stage 1. It is not a request to create every directory now.

```text
SourceThread/
  apps/
    web/                         # Created in S1-02
      src/app/
      package.json
      pnpm-lock.yaml
      .env.example
    backend/                     # Created in S1-02
      src/sourcethread/
        main.py
        api/health.py
        core/config.py
      tests/
      pyproject.toml
      uv.lock
      .python-version
      .env.example
      migrations/                # Added in S1-03
      alembic.ini
  infra/
    compose.yaml                 # Added in S1-03
    .env.example
  .github/workflows/              # Added in S1-05
  docs/
    design/foundation.md         # Finalized S1-01 design after review
    decisions/
    delivery/
  README.md
  AGENTS.md
```

Keep the Python API and future workers in one backend package with separate entry points when needed. Do not create empty identity, RAG, model-router, and memory implementations in the foundation. They arrive with their owning tasks.

This is a mixed-language repository, not necessarily a JavaScript workspace. With one frontend package, keep its manifest and lockfile under `apps/web`; no root Node dependency graph or Turborepo/Nx setup is needed yet. Add shared build coordination only when an actual dependency warrants it.

The Python `src` layout makes package imports explicit. Configure installation of that package through the selected build backend so tests do not pass only because the current working directory accidentally exposes source files.

## 5. Local process and network contract

| Component | Proposed local endpoint | Added in | Rule |
| --- | --- | --- | --- |
| Web | `http://localhost:3000` | S1-02 | Browser-facing development server |
| API | `http://127.0.0.1:8000` | S1-02 | Direct developer access; loopback binding by default |
| Project PostgreSQL | Host `127.0.0.1:5433`, container port 5432 | S1-03 | Dedicated Compose project, database and named volume; avoids relying on the existing service's default port |

Check actual port availability before binding; the listed ports are proposed defaults, not observations that they are free. If a port changes, change configuration and documentation together. Existing PostgreSQL databases remain untouched.

Proposed browser route in S1-04: browser calls `/api/v1/...` on the web origin; a thin Next.js development proxy/rewrite forwards to FastAPI. The backend remains authoritative for application behavior. Direct cross-origin browser calls with an explicit CORS allowlist are an alternative, but the same-origin path keeps local browser routing simpler and resembles a later ingress deployment.

The proxy must not become a second business-logic layer. Streaming and cancellation through the eventual deployed route need their own verification in Stage 4; success with a JSON health response does not establish SSE correctness.

Host development and container development use different database hostnames. Host processes use `127.0.0.1:5433`; any future Compose application process would use the database service name and internal port. Never copy the host connection string into a container unchanged and assume `localhost` refers to the database.

## 6. Configuration and secret ownership

Proposed configuration files:

- `apps/web/.env.local`: local frontend/server configuration, untracked. The API proxy target is server-side; it does not need a public browser environment variable.
- `apps/backend/.env`: local backend configuration, untracked. Resolve its location explicitly rather than relying on the shell's working directory.
- `infra/.env`: local Compose configuration, untracked. Example files contain placeholders and instructions, not real passwords.

Use validated settings with precedence **process environment → explicit local env file → safe defaults**. Configuration errors should identify the missing setting without printing a password-bearing URL. FastAPI documents typed settings with Pydantic; exact settings behavior will be covered by implementation checks. [FastAPI settings](https://fastapi.tiangolo.com/advanced/settings/)

Proposed backend keys include environment, log level, and a database connection setting when database functionality is introduced. The skeleton must not require a model-provider key or a database before it actually uses one. In S1-03, a database URL is required configuration; database unavailability is a readiness condition, not a reason for liveness to report a dependency failure.

Use explicit Node/Python version selection and project commands. Do not change the machine's global Python, Anaconda environment, or existing PostgreSQL configuration to satisfy the project. Runtime installation or Docker startup belongs to a later authorized implementation task and must be reported as such.

## 7. Database and migration contract

Propose an application-owned PostgreSQL schema, such as `app`, with its Alembic revision history. Reserve separate ownership for future LangGraph checkpoint tables; do not generate application migrations against engine-owned state indiscriminately.

S1-03 can demonstrate a meaningful initial migration by creating the application schema and recording its revision. Product tables arrive with their owning feature; we do not need dummy user/message tables to prove the migration tool starts.

Migration rules to formalize:

1. Migrations run as an explicit development/deployment command, not automatically in every API process startup.
2. Generated revisions are inspected for destructive or unintended changes before application.
3. Reapplying an already-applied revision must not create duplicate objects.
4. Local credentials, volume names, and host ports belong to this project; resetting development data is a separate explicit operation.
5. Do not promise every migration can be safely reversed. Describe compatibility and recovery per actual change.

SQLAlchemy documents Psycopg integration, including synchronous and asynchronous operation. Alembic describes autogenerated revisions as candidates requiring review. These are the capabilities supporting the recommendation; the exact dependency versions and application wiring remain untested. [SQLAlchemy Psycopg integration](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#module-sqlalchemy.dialects.postgresql.psycopg), [Alembic autogeneration](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)

PostgreSQL is the proposed application store. Chroma remains the planned dense retrieval component; this foundation choice does not replace it with pgvector. Chroma, lexical retrieval, object storage, Redis, and job workers are introduced when the relevant stage needs them.

## 8. Health-response contract

Define two different questions:

- **Liveness:** Is the API process responsive?
- **Readiness:** Can it perform the work expected at its current stage, including required dependencies?

Proposed routes and responses:

| Route | Expected behavior | Introduced |
| --- | --- | --- |
| `GET /api/v1/health/live` | HTTP 200, `{"status":"ok","service":"sourcethread-api"}`; no dependency calls | S1-02 |
| `GET /api/v1/health/ready` | HTTP 200 for configured required checks passing; HTTP 503 when a required check fails | S1-03 |

Readiness should perform a bounded database connection/query check and verify the required migration revision. It must not run migrations. A database answering a trivial query is not sufficient if the application's required schema is missing. The implementation can check the schema state at a suitable bounded cadence rather than adding an expensive probe on every request.

Use a limited response such as `{"status":"not_ready","checks":{"database":"unavailable"}}`; keep connection strings, exception traces, and credentials out of public responses. Logs may carry a request ID and a sanitized diagnostic. These routes are infrastructure signals, not proof of RAG quality or full product health.

## 9. Proposed command surface

These commands describe the future developer interface. They were not executed, and the referenced project files do not exist yet. Final S1-01 design will specify exact paths and flags; S1-02/S1-03 implement and verify them.

| Operation | Proposed command or convention | Owner task |
| --- | --- | --- |
| Install frontend from lockfile | `pnpm --dir apps/web install --frozen-lockfile` | S1-02 |
| Start frontend | `pnpm --dir apps/web dev` | S1-02 |
| Sync backend environment | `uv sync --project apps/backend --locked` | S1-02 |
| Start API | `uv run --project apps/backend uvicorn sourcethread.main:app --reload --host 127.0.0.1 --port 8000` | S1-02 |
| Start project database | `docker compose --env-file infra/.env -f infra/compose.yaml up -d db` | S1-03 |
| Apply migrations | `uv run --project apps/backend alembic -c apps/backend/alembic.ini upgrade head` | S1-03 |
| Stop database without deleting its volume | `docker compose --env-file infra/.env -f infra/compose.yaml stop db` | S1-03 |
| Frontend checks | Package scripts for lint, typecheck and build | S1-05 standardizes CI; relevant checks run earlier |
| Backend checks | Ruff lint/format checks, mypy and pytest using the backend project configuration | S1-05 standardizes CI; relevant checks run earlier |

Configure Alembic script locations and settings paths relative to explicit project/configuration locations, so root-invoked commands work consistently. Lockfile creation and dependency updates are separate maintenance actions; frozen/locked installation is for reproducing an existing lock.

Document ordinary commands before introducing a wrapper script. A root task runner can be considered later if repetition becomes painful; do not hide the basic tools before the owner understands them.

## 10. S1-01 execution breakdown after review

These are ordered steps within the existing S1-01 design task, not new implementation tasks that bypass the stage register.

| Step | Work | Result and completion check |
| --- | --- | --- |
| A. Resolve review feedback | Discuss requested changes and revise recommendations; confirm material preferences | The owner has a concrete agreed direction; disagreements and open matters are explicit |
| B. Finalize the layout and version policy | Record repository boundaries, supported runtime lines, exact selected patch/tool versions after current release checks, and lockfile ownership | S1-02 can create manifests without guessing; installation compatibility is still honestly pending |
| C. Finalize local development contracts | Specify ports, service names, configuration locations, secret boundaries, health responses, startup/check commands and expected failures | A reader can explain how the processes will communicate and distinguish liveness/readiness |
| D. Record scoped architecture decisions | Create a foundation/toolchain ADR; update only the accepted scope of the storage decision and maintain open retrieval/provider details | No broad proposed ADR is incorrectly marked fully accepted because one storage choice was reviewed |
| E. Publish the final design in the repository | Create `docs/design/foundation.md`, link the decision record, and update the stage's completion evidence | Local links and task references are valid; no unsupported “tested” claims or application code |
| F. Review and commit S1-01 | Inspect the document diff and consistency; commit the completed design with `S1-01` in the commit body | S1-01 can become Done; S1-02 becomes Ready, but does not start automatically from this review request |

The present review draft is not S1-01 completion. Discovery performed for it is preparatory evidence. The stage register remains Planned until the owner asks to proceed with the agreed task.

## 11. What will change in Git

For this review: a proposed plan document and a link from the stage record, with a focused local documentation commit. Do not change ADR statuses, generate manifests, install packages, start services, push, merge, or rewrite history as part of drafting the proposal.

After review and an instruction to proceed: finalize S1-01 in a focused documentation change. A later authorized S1-02 should use an implementation topic branch based on the agreed current history, with explicit attention to any unmerged documentation branch. Do not start from an old `main` and accidentally omit the plans. Publishing or merging the existing branch is a separate Git action, not presumed by plan approval.

## 12. Review checklist

The most useful feedback concerns:

1. **Scope:** Is S1-01's design-first boundary clear, with scaffolding next as S1-02?
2. **Layout:** One repository with frontend/backend subprojects, keeping future workers in the Python backend.
3. **Toolchain:** Next.js/TypeScript/pnpm and an explicitly managed Python/FastAPI/uv environment.
4. **Data:** Dedicated PostgreSQL with SQLAlchemy/Psycopg and Alembic, preserving Chroma for retrieval.
5. **Development:** Host application processes plus a project-owned database container; existing installations remain untouched.
6. **Verification:** Concrete health/configuration/migration behavior now, comparative benchmarks after runnable paths exist.

You do not need to know every tool to review the direction. Ask about any unfamiliar choice; the recommendation should remain explainable, and an alternative can be selected when its tradeoff better fits the project.
