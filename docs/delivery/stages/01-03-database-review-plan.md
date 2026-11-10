# S1-03 — Local database and migrations: review plan

Date: 10 November 2026

Status: Approved by the owner on 10 November 2026. Implementation is verified and awaiting review/commit; the Stage 1 tracker records actual evidence. This document retains the approved plan.

References: [Stage 1 tracker](01-foundation.md), [accepted foundation](../../design/foundation.md), [ADR-004](../../decisions/0004-foundation-toolchain-and-development-contracts.md), [storage responsibilities](../../decisions/0002-storage-responsibilities.md), [development guide](../../development/local-development.md).

## 1. Observable outcome

A developer can start SourceThread's isolated PostgreSQL container, apply its versioned schema, start the API, and determine whether the API can use the expected database schema. Ordinary database stop/start preserves data. Incorrect configuration, unavailable PostgreSQL, and missing migrations have distinct, safe outcomes.

This task establishes persistence infrastructure. It does not yet save user documents, accounts, messages, or conversations.

## 2. Terms and responsibilities

| Component | Job |
| --- | --- |
| PostgreSQL | Stores application data durably |
| Docker Compose | Defines and starts the local database service consistently |
| Named volume | Keeps database files beyond the lifetime of a container |
| Psycopg | Python driver that communicates with PostgreSQL |
| SQLAlchemy | Manages database connections, transactions, and later table mappings |
| Alembic | Applies reviewed, version-controlled schema changes and records their revision |
| Liveness | Answers whether the API process can respond |
| Readiness | Answers whether its required database and migration state are usable |

A PostgreSQL schema is a namespace inside a database. We will create the `app` namespace now; feature tables come in the stages that need them.

## 3. Approaches and recommendation

The technology direction is already accepted in S1-01. This comparison explains how we will implement it, rather than reopening settled choices.

| Choice | Alternative | Recommendation and tradeoff |
| --- | --- | --- |
| Dedicated database container | Reuse the existing native PostgreSQL service | Use Compose: version and storage isolation justify the Docker dependency. Reconsider only if Docker cannot run in the development environment. |
| Host-run API plus container database | Containerize API and database together | Keep the accepted host development workflow for now. It is simpler to debug; full deployment packaging belongs later. |
| SQLAlchemy + Psycopg + Alembic | Direct Psycopg with hand-managed SQL scripts | Keep the accepted stack for connection and migration lifecycle consistency. It adds concepts to learn; explicit SQL remains available. |
| Async application access, synchronous migrations | Synchronous database calls in API handlers | Use async access in the FastAPI path and an explicit synchronous migration command. This follows the application direction; it is not a claim of measured speed improvement. |
| Explicit migration command | Apply migrations at every API startup | Use explicit migrations: startup stays separate from schema changes and concurrent API processes cannot race to migrate. Developers must remember the migration step. |

Each concurrent operation must own its own session/transaction; a shared engine does not mean sharing one mutable session across requests. [SQLAlchemy async guidance](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html).

## 4. Included scope and boundaries

- Compose project `sourcethread`, service `db`, database `sourcethread`, and project-scoped named volume `postgres_data`.
- Bind database access to host `127.0.0.1:5433`, mapping to container port 5432. Preserve the existing native PostgreSQL service.
- Use the accepted PostgreSQL `18.6-bookworm` target; verify the image digest and platform before pulling. Resolve and lock compatible SQLAlchemy 2.x, Psycopg 3, and Alembic versions during implementation.
- Keep secrets in ignored local configuration; examples contain placeholders only. Preserve existing `.env` files and unrelated settings.
- Add application connection lifecycle, the initial schema migration, readiness, and focused automated checks.
- Extend the shared setup guide and backend README with real start/migrate/check/stop commands.

No frontend feature changes, cloud services, model calls, Redis, Chroma deployment, checkpoint tables, generic repository framework, product tables, load tests, or comparative benchmarks are included. Hosted CI remains S1-05.

The local development role may own the isolated project database and run migrations. This is a development convenience, not the production permission model. Separate migration/runtime privileges must be designed before deployment.

## 5. Dependency-ordered implementation steps

These are reviewable steps within S1-03. The stage file remains the authoritative tracker. Implement and verify one step at a time; do not commit automatically after a step.

### Step 1 — Establish the isolated local database

1. Check the Docker CLI, Compose plugin, engine availability, selected Linux-container context, available port, and any existing SourceThread containers/volumes. Do not assume the earlier stopped-engine observation is still current.
2. Verify the official image tag/digest and its data-directory convention. Add `infra/compose.yaml`, a placeholder-only `infra/.env.example`, and an initialization health check.
3. Configure required local credentials with clear missing-value errors. Do not silently use a committed default password, overwrite an existing volume, or stop an unrelated process to claim the port.
4. Start the project service and verify its version, host binding, database, and role using commands that do not print passwords. Avoid dumping expanded Compose configuration because it can contain secrets.

**Completion check:** The isolated database accepts an authenticated connection, and its storage is in the intended named volume. A container health check alone does not prove application readiness.

The official image documents a PostgreSQL 18+ storage layout change and initialization behavior. Validate the mount path against the chosen image; do not copy an older major's mount blindly. Changing initialization environment variables is not a password/schema migration for an existing volume. [Official PostgreSQL image](https://hub.docker.com/_/postgres).

### Step 2 — Add typed database configuration and connection lifecycle

1. Add and lock database dependencies in the backend project.
2. Require `DATABASE_URL` using the accepted `postgresql+psycopg` scheme. Validate it without exposing its value; document URL encoding for password special characters.
3. Add a small database module with an application-owned async engine and connection/session factory. Initialize resources through the app lifecycle and dispose them on shutdown. Do not make a successful database connection a prerequisite for starting the API process.
4. Set bounded connection/pool/query waits and disable SQL parameter echo. Use dependency injection so fast tests can substitute the database readiness probe.
5. Update existing tests to provide isolated synthetic configuration before application construction/import, without reading developer credentials or opening real connections.

**Completion checks:** Missing or malformed configuration fails startup with an actionable sanitized message. A valid URL targeting an unavailable database still permits liveness. Independent app factories do not share mutable database resources.

**Behavior change from S1-02:** Backend startup will require a database URL. The frontend starter still runs independently. The setup guide and examples must change in the same implementation increment.

### Step 3 — Introduce explicit migrations

1. Add `alembic.ini` and migration files with paths resolved from their configuration, so root-invoked commands work.
2. Use a synchronous migration connection and explicit configuration loading. Never store the working connection URL in `alembic.ini`, generated migration files, or error output.
3. Add a first handwritten revision that creates `app`; keep Alembic's revision table in `public`. Do not use `create_all()` as an alternative migration path.
4. Scope future autogeneration to application-owned metadata and objects. Ignore unrelated namespaces and future engine-managed tables.
5. Verify upgrade from an empty disposable database and repeat `upgrade head` without unintended changes. Verify the initial downgrade/re-upgrade only in that test database. Do not use `DROP SCHEMA ... CASCADE`; unexpected contents must prevent a destructive rollback.

**Completion checks:** The `app` schema exists, the recorded revision equals the expected head, repeat upgrades are harmless, and unrelated objects are preserved. Autogeneration produces candidate migrations requiring human review, not automatically trusted schema changes. [Alembic autogeneration guidance](https://alembic.sqlalchemy.org/en/latest/autogenerate.html).

### Step 4 — Implement readiness and recovery behavior

Keep `GET /api/v1/health/live` unchanged. Add `GET /api/v1/health/ready`, which checks connectivity, existence of `app`, and the recorded Alembic revision against the application's expected head. It must not apply migrations or repair the database.

Proposed response contract:

| Condition | HTTP | Body |
| --- | --- | --- |
| Database and required schema revision usable | 200 | `{"status":"ready","checks":{"database":"ok","schema":"ok"}}` |
| Cannot connect or query within the deadline | 503 | `{"status":"not_ready","checks":{"database":"unavailable"}}` |
| Database reachable but schema/revision table missing | 503 | `{"status":"not_ready","checks":{"database":"ok","schema":"missing"}}` |
| Recorded revision differs from expected revision | 503 | `{"status":"not_ready","checks":{"database":"ok","schema":"revision_mismatch"}}` |

Preserve request IDs and safe structured diagnostics; use `Cache-Control: no-store`. Handle database failures without returning driver messages, credentials, or SQL parameters. Unexpected programming faults still get the existing safe 500 path rather than being disguised as routine database outages.

Use a proposed five-second overall readiness deadline, with compatible bounded lower-level waits. This is an initial operating bound to test, not a measured latency objective. Verify timeout cleanup and connection return; avoid indefinite retries. Treat an invalid local migration graph as an actionable configuration/development error.

**Completion checks:** Ready after migrations; not ready before migrations or during outage; ready again after recovery without restarting the API. Liveness stays 200 during a database outage. Revision checks are a compatibility guard, not a complete audit for arbitrary manual schema drift.

### Step 5 — Verify reproducibility and document the workflow

Retain fast lint/format/type/unit checks without a running database. Add an explicitly selected database verification command for real PostgreSQL tests; selecting that command must fail clearly if its prerequisites are missing rather than silently skipping all tests.

The database suite must provision a uniquely named disposable test database inside the isolated project service. Refuse to run destructive scenarios against the configured development database or an arbitrary external URL. Track and clean up only resources the verification command created. Migration rollback, revision mismatch, and unrelated-object preservation tests run there.

Verify persistence with a synthetic marker in the disposable test database across a project service stop/start; remove the marker/database afterward. This also permits an actual outage/recovery check. Stop/start is deliberately confined to the named project service and coordinated so it does not interrupt active work. Ordinary tests must never run `down -v` or reset the development volume.

Extend the canonical setup guide with prerequisites, configuration, startup, migration commands, checks, stopping, restarting, and troubleshooting. Link to it from component READMEs. No browser verification is needed for this backend-only task.

## 6. Proposed file changes

| Area | Expected files |
| --- | --- |
| Local infrastructure | `infra/compose.yaml`, `infra/.env.example` |
| Dependencies/configuration | backend `pyproject.toml`, `uv.lock`, `.env.example`, `core/config.py` |
| Runtime database access | small `src/sourcethread/db/` module, lifecycle in `main.py` |
| Schema lifecycle | `alembic.ini`, `migrations/env.py`, template and initial revision |
| Health | existing `api/health.py` plus injectable readiness probe |
| Verification | settings/health tests, database integration tests, explicit database-check entry point |
| Documentation | shared development guide, backend README, foundation refinements and Stage 1 evidence |

Exact helper names and test organization are routine implementation choices. Do not create empty abstractions for future features.

## 7. Completion evidence required

- Locked installation, Ruff lint/format, mypy, and relevant tests pass; extend type coverage to new scripts/migration code as appropriate.
- Real PostgreSQL verification demonstrates initial/repeated migration, mismatch/missing state, recovery, preservation of unrelated objects, and persistence across a normal restart.
- Logs and error bodies do not reveal synthetic secret markers, including configuration and migration failures.
- Documented commands work from the repository root and preserve existing local configuration/data.
- Record selected versions, commands/results, limitations, and a short learning note. Mark S1-03 Awaiting review after implementation/verification; Done requires the reviewed commit.
- If Docker cannot run, record that specific limitation and leave database integration evidence incomplete. Unit-test success must not be reported as a real-database pass.

At plan creation, no tests, installations, image pulls, database creation, or runtime changes had been performed. Subsequent implementation evidence is recorded in the Stage 1 tracker. Documentation sources alone are not local runtime evidence.

## 8. Review and Git handoff

Review the scope, required-URL behavior, readiness contract, and ordered steps above. After approval, begin Step 1 only and progress through the verified increments, explaining material findings as they arise. Implementation approval does not authorize automatic commits, pushes, or merges.

This plan and its tracker link remain unstaged/uncommitted. Suggested planning commit: `docs(foundation): plan S1-03 database lifecycle`, paths `docs/delivery/stages/01-03-database-review-plan.md` and `docs/delivery/stages/01-foundation.md`.

After implementation is reviewed, suggest focused commits and a PR to `main` for S1-03. Publishing the planning branch is optional after a planning commit; merging an empty or planning-only branch is not a prerequisite for implementation. The current branch is local `codex/s1-03-local-database`; no rename is included in this task.
