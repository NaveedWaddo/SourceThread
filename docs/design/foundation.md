# SourceThread — Accepted Foundation Design

Date: 9 November 2026

Status: Accepted design for S1-01 following the owner's approval of the [review plan](../delivery/stages/01-01-foundation-review-plan.md). S1-02/S1-03 are committed and merged. S1-04 connection behavior is implemented and script-verified, awaiting owner UI checks, review, and commit. CI remains S1-05 work.

Decision: [ADR-004](../decisions/0004-foundation-toolchain-and-development-contracts.md). Progress: [Stage 1](../delivery/stages/01-foundation.md).

## 1. Scope and ownership

Use one repository with two application projects: `apps/web` for the Next.js interface and `apps/backend` for the Python application. Future API, ingestion, and investigation processes share the backend package with separate entry points. This accepts the code ownership boundary, not every proposed scheduling or deployment detail in the HLD.

Frontend dependencies belong to `apps/web/package.json` and `apps/web/pnpm-lock.yaml`. Backend dependencies belong to `apps/backend/pyproject.toml` and `apps/backend/uv.lock`. No root JavaScript workspace, shared private platform package, or monorepo build orchestrator is required now.

Application behavior and authorization remain in Python. The frontend may proxy API requests but must not become a second source of business rules. SourceThread remains independent of future learning projects.

## 2. Version baseline

The following targets were selected using release metadata on 9 November 2026. S1-02 verified the frontend/backend toolchain; S1-03 verified PostgreSQL and migration dependencies on 10 November 2026. See the [implementation record](../delivery/stages/01-foundation.md) and [setup guide](../development/local-development.md).

| Component | Selected baseline | How it will be recorded |
| --- | --- | --- |
| Node.js | 24.22.2 LTS | `apps/web/.node-version` and documented local/CI runtime selection |
| pnpm | 12.18.0 | Exact `packageManager` field in the frontend manifest; frozen lockfile installs |
| Next.js | 16.4.5, App Router | Direct frontend dependency and lockfile |
| React, TypeScript, Tailwind, ESLint | Compatible stable releases resolved in S1-02 | Exact resolved dependency graph in the frontend lockfile; no prerelease defaults |
| CPython | 3.13.18, standard GIL build | `apps/backend/.python-version`; project requires Python `>=3.13,<3.14` |
| uv | 0.13.7 | Backend `required-version` and documented local/CI selection |
| Python package build | Hatchling | Versioned build-system requirement selected and checked in S1-02 |
| FastAPI/Uvicorn, Pydantic Settings | Stable compatible versions resolved in S1-02 | Direct dependencies and `uv.lock` |
| Ruff, mypy, pytest, HTTPX2 | Development dependencies resolved in S1-02 | Backend dependency group and lockfile; checks standardized in S1-05 |
| PostgreSQL | 18.6, official `18.6-bookworm` image | Tag and manifest digest in S1-03 Compose configuration |
| SQLAlchemy, Psycopg, Alembic | SQLAlchemy 2.1.8, Psycopg binary 3.3.8, Alembic 1.20.1 | Exact versions resolved/locked and locally verified in S1-03 |

Runtime and package-manager pins are concrete now; library graph resolution is deliberately performed with the actual manifests in its implementation task. Do not invent a tested lockfile in a design document. If a selected target cannot be installed or resolved, record the specific failure and make an explicit version adjustment; do not silently fall back to the machine's default interpreter.

Release evidence:

- Node 24.22.2 is published as an LTS release; the official checksum manifest was also inspected. [Node release](https://nodejs.org/en/blog/release/v24.22.2)
- pnpm 12.18.0 metadata permits Node `>=18`; Next.js 16.4.5 metadata requires Node `>=20.9.0`. These declared constraints include the selected Node runtime, but do not establish application compatibility. [pnpm package metadata](https://registry.npmjs.org/pnpm/12.18.0), [Next.js package metadata](https://registry.npmjs.org/next/16.4.5)
- CPython 3.13.18 is a published security release. Astral's `20261026` standalone-build metadata includes the standard `x86_64-pc-windows-msvc` build. Use uv-managed Python rather than modifying Anaconda. [Python release](https://www.python.org/downloads/release/python-31318/), [standalone builds](https://github.com/astral-sh/python-build-standalone/releases/tag/20261026)
- uv 0.13.7 is published. Installing the selected version is later setup work; the previously observed local version was 0.9.26. [uv release](https://github.com/astral-sh/uv/releases/tag/0.13.7)
- PostgreSQL lists 18.6 as the current minor in its supported 18 line. The Docker Hub tag metadata reports an active Linux amd64 image. [PostgreSQL policy](https://www.postgresql.org/support/versioning/), [image metadata](https://hub.docker.com/v2/repositories/library/postgres/tags/18.6-bookworm)

Selected PostgreSQL multi-platform manifest digest:

```text
postgres:18.6-bookworm@sha256:f1ea2a1a4fb7b68d4836be1fdcb8a6466a89b072158bf9d97663600538c294c5
```

S1-03 reconfirmed the digest, pulled the image, and verified startup/migrations/recovery. PostgreSQL 18's named volume is mounted at `/var/lib/postgresql`. Later security updates are deliberate dependency changes with checks and a commit, not a permanent commitment to an aging patch.

## 3. Repository layout and task boundaries

```text
apps/
  web/                              # S1-02
    src/app/
    package.json
    pnpm-lock.yaml
    .node-version
    .env.example
  backend/                          # S1-02
    src/sourcethread/
      main.py
      api/health.py
      core/config.py
    tests/
    pyproject.toml
    uv.lock
    .python-version
    .env.example
    migrations/                     # S1-03
    alembic.ini
infra/
  compose.yaml                      # S1-03
  .env.example
.github/workflows/                  # S1-05
docs/
```

Install the backend package from its `src` layout through Hatchling; application imports must not rely on an incidental shell working directory. Make the FastAPI instance available as `sourcethread.main:app`; use an application factory internally so tests can supply settings without mutating process-global state.

Create feature modules only when their tasks need them. S1-02 does not add placeholder RAG, provider, identity, queue, or memory implementations. S1-03 demonstrates schema management; S1-04 adds real browser-to-API behavior; S1-05 adds CI; S1-06 verifies reproducibility. No cloud service or paid provider is needed for these foundation steps.

## 4. Processes, ports, and browser routing

Run frontend and backend on the host for development. Run the project database in Docker Compose with project name `sourcethread`, service name `db`, and a dedicated named volume `postgres_data` under that project. Use database name `sourcethread` and a project-local role; supply its password through local configuration. The existing PostgreSQL 16 service is not used or altered.

| Process | Default | Binding and ownership |
| --- | --- | --- |
| Web | `http://localhost:3000` | Local development; loopback-bound by default |
| API | `http://127.0.0.1:8000` | Loopback only for host development |
| PostgreSQL | Host `127.0.0.1:5433` to container 5432 | Dedicated project database and volume |

Check ports before startup. An occupied port requires an explicit configuration adjustment or a clear failure, not silent connection to a different application. Do not terminate unrelated processes to free a port.

In S1-04, the browser uses native fetch against its own origin's `GET /api/v1/health/ready`. A narrow Next.js route handler forwards to that fixed path on server-only `API_ORIGIN`. This refines the accepted thin forwarding boundary: a rewrite is shorter, but a handler can validate responses, normalize outages, and enforce a deadline. Direct cross-origin browser requests would introduce CORS configuration without helping this interaction. No backend rules move into Next.js.

The browser keeps this one request in local React state; a global store and Axios add no needed capability here. Revisit TanStack Query when real collections/sources need shared server-data caching. Revisit routing when authentication, uploads, or SSE impose concrete requirements; this health check does not establish those future behaviors.

The route uses the Node runtime, disables caching, and never forwards browser cookies, authorization, query parameters, or arbitrary headers. Redirects are not followed. Only recognized readiness bodies and a UUIDv4 backend request ID pass through; raw upstream text and extra fields do not. Client cancellation aborts forwarding where the server provides a cancellation signal. There is no polling or automatic retry loop.

The `/dev/connection` view and its home-page link exist only in development; production requests to the view return 404. The forwarding health endpoint remains available in production. The owner's manual visual/interaction check is separate from scripted HTTP verification.

Host database URLs use `127.0.0.1:5433`. Future container application processes would use `db:5432`; `localhost` inside a container refers to that container. Compose networking and production networking will be documented separately.

## 5. Configuration contract

| Configuration | Owner and default behavior |
| --- | --- |
| `apps/web/.env.local` | Untracked frontend server settings; example file is `apps/web/.env.example` |
| `API_ORIGIN` | Server-only web setting, local default `http://127.0.0.1:8000`; never expose provider keys through public frontend variables |
| `apps/backend/.env` | Explicit backend-project-relative file, independent of shell working directory |
| `APP_ENV` | Validated environment name; default `development` for local setup |
| `LOG_LEVEL` | Validated level; default `INFO`; startup/errors must not print credentials |
| `DATABASE_URL` | Introduced and required when S1-03 enables database functionality; Psycopg SQLAlchemy URL using `postgresql+psycopg` |
| `infra/.env` | Untracked Compose settings for project-local database credentials and host-port override |

`API_ORIGIN` must be an HTTP(S) origin without credentials, a path prefix, a query, or a fragment. Missing means the local default; an explicitly empty/malformed value fails configuration validation without echoing the value. Next.js validates at startup/build and the route validates runtime configuration defensively. The setting is read on the server, not embedded in client bundles; restart the server after changing it. Do not put it in `NEXT_PUBLIC_*` or `next.config.env`.

Pydantic settings precedence is process environment, then explicit local env file, then safe defaults. Missing or invalid required configuration produces an actionable sanitized startup error. Add a secret-free `.env.example` for each owner, with instructions to fill placeholders; do not create a committed working password.

S1-02 liveness and the starter UI do not require a database URL or provider key. In S1-03 a syntactically valid database setting is required, but a temporarily unreachable database makes readiness fail while liveness can still succeed. Configuration validity and service availability are different checks.

Install project tools/interpreters with explicit versions and project/user-local isolation in the owning implementation task. Leave the global Anaconda environment, Python launcher configuration, and existing database service intact. Use the same selected tool versions in CI when CI is added.

## 6. Database and migration contract

PostgreSQL is the accepted application store. SQLAlchemy provides the application database layer; Psycopg is the driver. Use async sessions for async API/worker paths and a deliberate synchronous migration engine. Do not perform blocking database calls inside an async handler. Alembic owns application schema migrations.

Application schema name: `app`. Set Alembic's revision table in `public` initially, so it can track the first revision that creates `app`; application metadata and autogeneration must be explicitly limited to application-owned objects. Future checkpoint tables remain engine-owned, with their namespace and lifecycle decided before integrating the checkpointer. Do not let autogeneration propose dropping them.

S1-03's first meaningful revision creates `app`; feature tables come later. Migrations run explicitly, not on every API startup. Configure Alembic's script location relative to `%(here)s` so the documented root command works. Review candidate migrations by hand. Preserve migrations in Git and check both a clean database and repeat application of the current revision. Reversal of destructive migrations is not universally safe; recovery is change-specific.

The selected PostgreSQL image's data-directory and volume convention must be checked when writing Compose; do not blindly reuse a mount path from a different PostgreSQL major. Startup/stop commands preserve the named volume. Deleting or resetting data is a separate explicit operation.

This acceptance does not select pgvector or remove Chroma. The lexical implementation, object store, checkpoint storage, Redis adoption, and job mechanism remain as scoped in the broader architecture decisions.

## 7. Health and error contract

| Route | Behavior | Owner task |
| --- | --- | --- |
| `GET /api/v1/health/live` | HTTP 200 with `{"status":"ok","service":"sourcethread-api"}`; no dependency calls | S1-02 |
| `GET /api/v1/health/ready` | HTTP 200 only when required database connectivity and migration checks pass; otherwise HTTP 503 | S1-03 |

Readiness uses a bounded query and checks the database revision against the application's required Alembic head. It does not run migrations. A schema mismatch is distinguishable from an unreachable database in sanitized diagnostics. Example failure body: `{"status":"not_ready","checks":{"database":"unavailable"}}`. Keep credentials, raw driver exceptions, and private content out of responses.

Generate a request ID for backend requests, return it in `X-Request-ID`, and include it in structured logs. Do not trust arbitrary incoming text as a log field without validation; a server-generated ID is sufficient initially. Configuration and dependency errors should be reproducible in tests without leaking a password-bearing URL.

Health routes report process/dependency state, not answer quality, access-policy completeness, or production readiness.

### S1-04 forwarding contract

| Upstream outcome | Web HTTP response |
| --- | --- |
| Ready, database/schema both `ok` | 200, validated readiness body |
| Database `unavailable`, or database `ok` with schema `missing`/`revision_mismatch` | 503, validated `not_ready` body |
| API unreachable | 502, `API_UNAVAILABLE` |
| Non-JSON, malformed, contradictory, redirected, or otherwise unsupported response | 502, `INVALID_API_RESPONSE` |
| Forwarding deadline expires | 504, `API_TIMEOUT` |
| Invalid runtime origin configuration | 500, `API_CONFIGURATION_ERROR` (normally prevented at startup) |
| Incoming request cancelled | 408, `REQUEST_CANCELLED`, if a response can still be delivered |

Transport errors use `{ "error": { "code": "...", "message": "safe fixed text" } }`; browser text comes from local recognized codes, never arbitrary upstream messages. All forwarding responses use `Cache-Control: no-store`. A valid readiness failure is distinct from an unreachable service. The API's five-second readiness bound sits inside a seven-second forwarding deadline and ten-second browser deadline. These are initial failure bounds, not benchmark measurements. Browser cancellation on unmount is silent; users retry explicitly after an error.

## 8. Developer commands to implement

Commands below run from the repository root. S1-02 web/backend and S1-03 database/migration commands are verified. None were executed during S1-01.

| Action | Command |
| --- | --- |
| Frontend reproducible install | `pnpm --dir apps/web install --frozen-lockfile` |
| Frontend development | `pnpm --dir apps/web dev` (script binds localhost:3000) |
| Backend reproducible install | `uv sync --project apps/backend --locked` |
| API development | `uv run --project apps/backend uvicorn sourcethread.main:app --reload --reload-dir apps/backend/src --host 127.0.0.1 --port 8000 --loop asyncio:SelectorEventLoop --no-access-log` |
| Start database | `docker compose --env-file infra/.env -f infra/compose.yaml up -d db` |
| Apply migrations | `uv run --project apps/backend alembic -c apps/backend/alembic.ini upgrade head` |
| Inspect migration revision | `uv run --project apps/backend alembic -c apps/backend/alembic.ini current` |
| Stop database, retain volume | `docker compose --env-file infra/.env -f infra/compose.yaml stop db` |
| Frontend static/build checks | `pnpm --dir apps/web lint`, `pnpm --dir apps/web typecheck`, `pnpm --dir apps/web build` |
| Frontend aggregate checks | `pnpm --dir apps/web check` (or `check:quick` without the build) |
| Frontend focused behavior tests | `pnpm --dir apps/web test` (Node's built-in runner with TypeScript stripping) |
| Real Next HTTP contract checks | `pnpm --dir apps/web check:http` (isolated production build and controlled upstream fixtures) |
| Next plus real API/database recovery | `pnpm --dir apps/web check:http --real-api` (requires configured backend and migrated database) |
| Backend aggregate checks | `uv run --project apps/backend --locked python apps/backend/scripts/check.py` |
| Isolated real-database checks | `uv run --project apps/backend --locked python apps/backend/scripts/check_database.py` (add `--restart-service` for coordinated outage/persistence verification) |
| Backend lint | `uv run --project apps/backend ruff check --config apps/backend/pyproject.toml apps/backend` |
| Backend format check | `uv run --project apps/backend ruff format --check --config apps/backend/pyproject.toml apps/backend` |
| Backend type check | `uv run --project apps/backend mypy --config-file apps/backend/pyproject.toml apps/backend/src apps/backend/scripts apps/backend/migrations` |
| Backend behavior checks | `uv run --project apps/backend pytest -c apps/backend/pyproject.toml apps/backend/tests` |

Initial lockfile generation is separate from frozen installation. Implement dependency manifests and generate locks in S1-02; do not claim the locked commands work before locks exist. Explicit configuration paths prevent project-specific settings from being lost when a command runs at the repository root.

Owner preference recorded during the S1-02 follow-up: use scripted verification by default, and provide manual browser checks for the owner. Do not perform browser inspection/automation unless explicitly requested. Aggregate commands are implemented now; hosted CI remains S1-05 work.

## 9. Verification responsibilities

- **S1-01 completed design:** Owner approval recorded; boundaries/alternatives preserved; runtime metadata inspected; configuration, health, migration and command contracts defined; links, task references and whitespace checked; reviewed documentation committed.
- **S1-02:** Install selected runtimes/dependencies without altering unrelated environments; verify imports, app startup, liveness, settings validation and basic request IDs; build the frontend and inspect the starter UI. Run checks relevant to the code. Record exact dependency locks and any compatibility correction.
- **S1-03:** Start isolated database; apply/check migrations; verify readiness on normal, unreachable and schema-mismatch states. Preserve local data across ordinary stop/start.
- **S1-04 onward:** Browser/API success and failure behavior, CI configuration, and fresh-setup reproduction are separately demonstrated by their tasks.

No provider requests, cloud provisioning, runtime benchmark, Docker startup, or database connection occurred in S1-01. S1-03 subsequently verified Docker and database behavior as recorded in the stage tracker. Confirm executable selection before installation: bare `python` previously resolved to Anaconda and `py` selected another Python.

## 10. Remaining decisions

Application dependency graphs are locked for S1-02/S1-03. Providers, identity integration, cloud, budget, quota edge policies, source formats, checkpoint integration, retrieval deployment, worker scheduling, and production operating limits remain assigned to their owning tasks. Approval of the foundation does not imply accepting those decisions.

S1-03 is integrated through PR #3. S1-04 implements the forwarding boundary and development connection view; its current review/verification state is recorded in the Stage 1 tracker. S1-03 uses an explicit selector loop for Psycopg async access on Windows, without changing process-global policies. S1-02 uses HTTPX2 because the resolved Starlette test client prefers it; TypeScript 6 and ESLint 9 satisfy the current lint plugins' declared compatibility. Uvicorn's raw access log is disabled so it cannot duplicate application diagnostics with raw query strings.
