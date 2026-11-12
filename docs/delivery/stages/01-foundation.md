# Stage 1 — Implementation Foundation

Stage status: In progress — S1-01 through S1-03 complete; S1-04 implemented and script-verified, awaiting owner UI checks, review, and commit.

Date: 8 November 2026

Related: [Roadmap](../roadmap.md) · [Architecture](../../design/architecture.md) · [Git workflow](../git-workflow.md)

## 1. Outcome and boundaries

Establish a reproducible local development path with frontend, backend, required local dependencies, migration setup, and useful verification. A small UI-to-API interaction must demonstrate that the foundation works.

This stage does not implement signup, collections, document ingestion, model inference, or the full orchestration engine. Those outcomes have their own stages. No provider credentials or cloud spending are needed merely to scaffold the application.

Proposed architecture choices remain proposals until the relevant task records a reasoned decision. Full benchmark comparisons are not required to choose a working implementation direction.

## 2. Ordered task register

| ID | Task | Depends on | Status |
| --- | --- | --- | --- |
| S1-01 | Define foundation layout, toolchain, and development contracts | Current product and architecture documents | Done |
| S1-02 | Scaffold frontend and backend with configuration and basic health | S1-01 | Done |
| S1-03 | Establish required local dependencies and migration lifecycle | S1-02 | Done |
| S1-04 | Demonstrate a frontend-to-API interaction and failure state | S1-03 | Awaiting review |
| S1-05 | Configure relevant automated checks and CI | S1-04 | Planned |
| S1-06 | Verify setup instructions and review the stage | S1-05 | Planned |

The dependency order is intentionally sequential for learning. Refine task steps before execution; split a task if its actual scope becomes too large.

## 3. S1-01 — Define the foundation

**Outcome:** A concise foundation design supplies enough decisions to scaffold without guessing.

**Review and decision:** The owner approved the [S1-01 proposal](01-01-foundation-review-plan.md) on 9 November 2026. The current contract is the [accepted foundation design](../../design/foundation.md), with scoped acceptance in [ADR-004](../../decisions/0004-foundation-toolchain-and-development-contracts.md). This completes a design task, not the application skeleton.

**Plan:**

1. Inspect the machine and repository tool availability; do not assume runtime versions or installed container tools.
2. Compare practical repository layouts and recommend one that keeps frontend/backend responsibilities clear without introducing a shared platform dependency.
3. Select dependency managers, runtime versions, and basic tooling using current compatibility information at implementation time.
4. Record configuration ownership, local service topology, startup/check commands, and a small health-response contract.
5. Resolve which database and migration tool the foundation will use; make any accepted ADR changes explicit. Define separate application and future checkpoint ownership without inventing product schemas yet.

**Completion checks:** The resulting design identifies paths, processes, ports/configuration, dependencies, health behavior, verification commands, and unresolved decisions. It contains no real secrets and no claim that the application exists.

**Learning focus:** Repository boundaries, configuration, reproducibility, migrations, and why development topology differs from production deployment.

**Completion evidence — 9 November 2026:**

- Recorded owner approval and finalized repository layout, toolchain, local configuration/routing, database/migration ownership, health responses, and explicit root-invoked commands.
- Verified selected runtime/tool versions through official release/registry metadata, managed Windows Python build availability, and the PostgreSQL image tag/manifest. No installers or application dependencies were run.
- Checked local Markdown links, code fences, requirement references, stage task/detail consistency, and Git whitespace; reviewed the documentation diff. Validation is recorded in the task's completion commit, identified by `S1-01` in its body.
- Kept application setup, actual dependency resolution, Docker startup, migrations, and runtime checks pending in S1-02 onward. The local Docker engine was unavailable during discovery.
- Learning note: a runtime version declaration, a package lockfile, and a successful runtime check establish different things. Explicit interpreter selection avoids accidentally building against the existing Anaconda environment. Liveness, readiness, and migration application are separate responsibilities.

## 4. S1-02 — Scaffold application processes

**Outcome:** The selected frontend and backend start locally with documented configuration.

**Plan:** Create the selected project structures and dependency lockfiles; add configuration validation and placeholder-only environment examples; implement an application liveness response; display an honest starter UI; record basic structured request identifiers without private content.

**Completion checks:** Both processes start using documented commands; backend liveness responds; invalid configuration produces a useful sanitized error; no provider call is needed to run the skeleton. No setting is required yet: safe defaults are intentional. Database configuration becomes required in S1-03. Run the relevant build/static checks.

**Learning focus:** Process startup, dependency management, typed configuration, and liveness versus dependency readiness.

**Implementation and verification — 9 November 2026 (historical pre-commit record):**

- Added independently managed Next.js and FastAPI projects with exact direct dependencies, generated lockfiles, and placeholder-only environment examples. Installed pinned Node/pnpm/uv in a user-local tools directory and selected uv-managed CPython; existing global tools, Anaconda, and PostgreSQL were left intact.
- Backend uses a package installed from `src`, an application factory, validated settings, exact liveness JSON, fresh server-generated request IDs, and allowlisted JSON diagnostics. Unknown routes log `unmatched`; raw URLs, query strings, headers, body content, and exception messages are excluded from these diagnostics. Uvicorn access logging is disabled in the startup command.
- Added an honest static frontend explaining the intended workspace; future capabilities are labelled as planned. No pretend upload, chat, or backend connectivity controls.
- Passed frozen pnpm installation and locked uv synchronization; frontend lint, generated route types/TypeScript checks, and production build; backend Ruff lint/format checks, strict mypy, and **11 tests** without warnings. Exact commands are in the [development guide](../../development/local-development.md).
- Tests cover settings defaults and precedence, deterministic dotenv selection, sanitized invalid startup, liveness/readiness distinction, concurrent request-ID uniqueness, content-free diagnostics, safe 500 responses, and independently configured app factories.
- Started both development processes and observed frontend HTTP 200 and exact backend HTTP 200 liveness JSON with `X-Request-ID` and `Cache-Control: no-store`. Inspected the rendered starter page in the browser, including its heading, planned capabilities, and footer at the available narrow viewport.
- Compatibility findings: TypeScript 6.0.3 and ESLint 9.39.5 fit the resolved lint plugins; latest major releases were outside some peer ranges. Switched the test dependency from HTTPX to HTTPX2 2.16.0 after the resolved Starlette test client warned about the legacy fallback. No peer constraints were bypassed. Next.js generated its local framework instruction file, retained under `apps/web/AGENTS.md`.
- Learning note: a lockfile records dependency resolution; a frozen reinstall checks reproducibility of that resolution; type checks, tests, build, and live inspection establish different behavior. A successful liveness response says nothing about future database readiness or retrieval quality.
- Remaining: owner review and commit. No paths staged and no commit, push, merge, database setup, browser/API integration, or CI run performed. The next task is S1-03 after this review cycle. Comparative benchmarks remain deferred.

**Implementation commit:** `3fe4fc1` — `feat(foundation): scaffold web and API applications`, committed and pushed by the owner after review. The owner subsequently authorized the two-PR integration and status correction. Original pre-commit evidence below is retained as history, not current Git status.

**Owner-requested onboarding/verification follow-up — 9 November 2026:**

- Added short frontend/backend READMEs linked to one canonical setup guide, root-level discovery links, contributor checkout guidance, and an explicit PostgreSQL-not-yet-implemented section. The guide includes an owner-run visual/startup checklist; current owner verification is pending.
- Added frontend `check:quick` and `check` scripts, and a dependency-free Python backend check runner. They reuse existing tools, stop on failure, and are suitable entry points for later CI. This refines S1-02's developer experience; it does not complete S1-05 or add a hosted workflow.
- The backend runner initially stopped correctly on a Ruff import-classification failure. Declared `sourcethread` as first-party explicitly and normalized the two test import groups so repository-root and backend-root execution agree. Ruff lint/format, mypy (including the runner), and all 11 tests then passed; a repository-root Ruff invocation also passed.
- The previously documented local tools directory was absent during this follow-up. Restored the pinned tools locally and added a missing-directory guard to the activation instructions; global installations were preserved. The first frontend check used the older global environment and is not evidence for the pinned toolchain; a pinned rerun is recorded separately below.
- Recorded script-first verification and no agent browser use unless requested in AGENTS.md. No browser was opened for this follow-up. Documented commit/push/PR/merge recommendations without executing Git mutations.
- Final frontend aggregate rerun passed ESLint, Next route generation/TypeScript, and production build with Node 24.22.2 and pnpm 12.18.0 explicitly selected. Backend aggregate passed with uv 0.13.7 and Python 3.13.18. Local documentation links and changed/new-file whitespace checks passed. Owner visual checks and fresh-machine reproduction remain pending; all changes remain unstaged and uncommitted.

S1-02 completion update: the owner authorized integration after committing the scaffold. The application checks above passed, and the earlier rendered-page inspection remains recorded evidence. The owner's newer manual checklist is still pending and is not reported as passed. Hosted CI is not configured; no new application tests were needed for this documentation-only status correction. S1-03 has not started.

Integration records: [architecture PR #1](https://github.com/NaveedWaddo/SourceThread/pull/1) and [scaffold PR #2](https://github.com/NaveedWaddo/SourceThread/pull/2). GitHub is authoritative for their current merge state; original commit identities are preserved.

## 5. S1-03 — Local dependencies and migrations

**Outcome:** Selected dependencies can be started reproducibly, and database changes have a versioned execution path.

**Review plan:** [S1-03 database lifecycle plan](01-03-database-review-plan.md), approved 10 November 2026. Execute five ordered steps: isolated Compose service; database configuration/lifecycle; explicit migrations; readiness/recovery; integration verification and onboarding. Approval does not authorize commits or publication.

**Plan:** Add the local database setup and only the dependencies required by the foundation; define persistence and readiness checks; configure the migration tool and verify its lifecycle with a minimal justified schema or fixture. Do not create empty tables for the entire future product. Record how later Chroma, object storage, and worker needs will be introduced without claiming they already work.

**Completion checks:** A clean local database reaches the expected migration version; applying the current migrations again causes no unintended change; a stopped dependency produces a visible readiness failure. Document how data persists and how development reset differs from ordinary startup; do not delete existing user data to demonstrate reset.

**Learning focus:** Schema history, persistent volumes, dependency readiness, and safe local setup.

**Implementation evidence — 10 November 2026 (recorded before owner review/commit):**

- Verified local Linux Docker Engine 29.9.3/Compose 5.7.0, the unused project port, absence of existing project containers/volumes, and the accepted PostgreSQL 18.6 image digest. Started `sourcethread/db` on `127.0.0.1:5433` with volume `sourcethread_postgres_data` mounted at `/var/lib/postgresql`. Existing native PostgreSQL was not used or altered.
- Created ignored local database credentials and appended the required URL without replacing existing backend settings. Confirmed local env files remain ignored. Examples contain no working secret.
- Locked SQLAlchemy 2.1.8 with async support, Psycopg binary 3.3.8, and Alembic 1.20.1. Added required secret-wrapped database settings, lifecycle-owned async engine/session factory, and explicit synchronous migrations. The initial revision creates only `app`; Alembic revision metadata lives in `public`.
- Moved the factory to import-safe `application.py`; `main.py` retains the ASGI entry point and startup validation. Application startup does not connect or migrate. Readiness uses bounded connectivity/schema/revision checks and returns safe 200/503 diagnostics; liveness is unchanged.
- Passed locked uv synchronization, Ruff lint/format, strict mypy over source/scripts/migrations, and **22 fast tests**. Tests use synthetic settings with no running database requirement.
- Passed `uv run --project apps/backend --locked python apps/backend/scripts/check_database.py --restart-service`: initial/repeated upgrade, empty-schema downgrade/re-upgrade, revision mismatch and recovery, unmanaged-object/autogeneration protection, refusal to drop a populated schema, query-timeout cleanup, actual service outage/recovery without an API restart, and marker persistence across stop/start. The script used a unique disposable database; cleanup succeeded and zero `st_test_...` databases remained.
- Applied the development database migration and verified `0001_application_schema (head)`. A separate real Uvicorn process, using an available temporary loopback port, returned HTTP 200 for liveness and readiness with a request ID; the smoke process was stopped afterward. The project database remains running and healthy for owner review.
- Compatibility finding: installed Psycopg cannot use Windows' Proactor event loop. Startup instructions explicitly select `asyncio:SelectorEventLoop`; database TestClient verification uses the same compatible loop. No process-global event-loop policy or unrelated Python installation was changed.
- Learning note: a healthy container, a reachable database, a migrated schema, and an HTTP-ready application are separate checks. Migration rollback is safe only under explicit ownership constraints; this revision refuses nonempty-schema deletion rather than cascading through unknown data.
- No frontend files changed or browser inspection was performed. Prior frontend validation was not repeated. Hosted CI, deployment, product tables, and comparative benchmarks remain pending their tasks. Owner UI checks remain pending from S1-02.
- Final review confirmed local documentation links, changed/new-file whitespace, ignored credential files, and an empty Git index. A negative test rejected a non-local `DOCKER_HOST` before connecting; the normal real-database suite then passed again with cleanup. The blank-password Compose example is intentionally not runnable until configured.

**Review/Git handoff:** No staging, commit, push, or PR action is authorized by implementation approval. Suggested commit: `feat(database): add local PostgreSQL migrations and readiness`, with `S1-03` and the validation summary in its body. Reviewed scope: `infra/compose.yaml`, `infra/.env.example`, backend source/dependencies/migrations/scripts/tests/README, root README, and the changed delivery/design/development documents. Local env files and generated environments/caches must remain excluded. After owner review and an authorized commit, recommend pushing this topic branch and opening a PR to `main`; merge only after review. S1-04 has not started.

**Integration update — 10 November 2026:** The owner committed S1-03 as `696cea9` and [PR #3](https://github.com/NaveedWaddo/SourceThread/pull/3) merged into `main` at `c26f2a9`. Fresh GitHub/remote inspection confirmed integration before S1-04 began. S1-03 is Done; the original pre-commit handoff above is historical evidence. Outstanding owner UI checks are not silently marked passed.

## 6. S1-04 — Connect UI and API

**Outcome:** The browser performs a small real API interaction and presents both success and failure clearly.

**Review plan:** [S1-04 frontend/API connection plan](01-04-api-connection-review-plan.md), approved 10 November 2026. Uses native fetch, local React state, a narrow Next.js route handler, and script-based verification plus owner-run UI checks. S1-03 integration is confirmed; implementation is on `codex/s1-04-api-connection` from updated remote main. Approval does not authorize commits or publication.

**Plan:** Implement the chosen routing/proxy arrangement, a typed response contract, and loading/success/error states. Use a development-oriented connection/status view, not a pretend chat product. Handle unavailable backend responses visibly.

**Completion checks:** The UI obtains the expected response; stopping the backend shows the intended error; restarting permits recovery. The interface exposes no secrets. Verify the path through the browser or an appropriate end-to-end check.

**Learning focus:** Browser/server boundaries, API contracts, error handling, and local request routing.

**Implementation evidence — 10 November 2026 (awaiting owner review/commit):**

- Verified S1-03's merged PR #3 and created `codex/s1-04-api-connection` from remote main `c26f2a9`. Preserved the existing plan/tracker edits and local configuration. No backend source, database schema, dependency versions, or lockfiles changed.
- Added the development-only `/dev/connection` view using native fetch and local React state. It provides explicit checks, loading, readiness/dependency failure, transport failure, Retry, and a validated request ID. In-flight work is aborted on unmount; there is no polling or automatic retry loop. Component rendering and keyboard behavior still require owner checks.
- Added fixed `GET /api/v1/health/ready` forwarding with server-only validated `API_ORIGIN`, no caching, allowlisted bodies/headers, and sanitized transport errors. The server rejects raw HTML, inconsistent status/body pairs, redirects, and unexpected response shapes. Browser credentials/query strings are not forwarded. The seven-second upstream and ten-second browser deadlines are failure bounds, not measured performance claims.
- Passed `pnpm --dir apps/web check` with explicitly selected Node 24.22.2/pnpm 12.18.0: ESLint, Next route generation/TypeScript, **24 focused tests**, and production build. Tests cover all readiness variants, configuration/payload rejection, deadline, cancellation, and retry helpers. Node's built-in TypeScript support avoided another testing dependency.
- Passed `pnpm --dir apps/web check:http --real-api`: a separate production build and actual Next server exercised all readiness variants, malformed HTML/JSON, contradictory status, redirects, seven-second timeout, outage/recovery, no-store/request-ID/header handling, production diagnostic-page 404, and absence of the configured origin from client JavaScript. Controlled fixtures establish the forwarding contract, not database behavior.
- The same HTTP command separately verified **Next → real FastAPI → migrated PostgreSQL**, stopped only its owned API, observed safe 502, restarted that API, and recovered to 200 without restarting the web server. The same build accepted a different runtime origin. Script-owned processes were cleaned up; the shared development database was neither reset nor stopped. Generated framework references were restored to the ordinary `.next` location.
- Updated root/component onboarding, the canonical development guide, accepted foundation details, and roadmap. The HTTP script uses `.next-http-check` to avoid replacing a dev build; shared type files mean check/build commands must run sequentially. No browser was launched. Backend unit tests were not repeated because backend code did not change; its real integration was checked above. Hosted CI remains S1-05.
- Learning note: TypeScript types cannot validate a network response. Runtime validation, preserved 503 dependency failures, transport error normalization, and independent deadlines each solve different failure modes. Helper tests, production HTTP checks, real dependency checks, and manual UI checks establish different evidence; none is a latency benchmark.
- Final diff review checked all 23 changed/new paths for whitespace and local documentation links, confirmed private configuration/build/log paths remain ignored, and confirmed the Git index is empty. No secrets or generated outputs are included in the suggested commit scope.

**Pending owner checks:** Follow the [manual checklist](../../development/local-development.md#manual-checks-for-the-owner): ready/loading feedback, keyboard use, narrow/wide layout, backend-stop error, Retry after restart, and navigation during a request. No visual or React interaction pass is claimed. Review the unstaged diff/new files before committing.

**Git handoff:** Suggested commit: `feat(web): connect frontend to API readiness`, with `S1-04` and validation in its body. Exact reviewed scope: `.gitignore`, `README.md`, `apps/web/.env.example`, `apps/web/README.md`, `apps/web/eslint.config.mjs`, `apps/web/next.config.ts`, `apps/web/package.json`, `apps/web/tsconfig.json`, `apps/web/src/app/page.tsx`, `apps/web/src/app/api/v1/health/ready/route.ts`, `apps/web/src/app/dev/connection/page.tsx`, `apps/web/src/app/dev/connection/connection-check.tsx`, `apps/web/src/lib/health/config.ts`, `apps/web/src/lib/health/contract.ts`, `apps/web/src/lib/health/forward.ts`, `apps/web/src/lib/health/client.ts`, `apps/web/tests/health.test.ts`, `apps/web/scripts/check-http.mjs`, `docs/design/foundation.md`, `docs/development/local-development.md`, `docs/delivery/roadmap.md`, this tracker, and `docs/delivery/stages/01-04-api-connection-review-plan.md`. Leave all changes unstaged and uncommitted. After owner checks/review and an authorized commit, recommend pushing the topic branch and opening a focused PR to `main`; merge after review. No commit, push, PR creation, or merge is executed in this task. S1-05 implementation has not begun.

## 7. S1-05 — Automated checks and CI

**Outcome:** Contributors have consistent commands to verify changes, and the repository has a CI workflow expressing those checks.

**Plan:** Configure relevant formatting/lint/type/build checks and meaningful tests for behavior already implemented. Run them locally and add the corresponding CI configuration with dependency installation from lockfiles. Keep credentials and model APIs unnecessary for foundation checks.

**Completion checks:** Local checks pass; the workflow references real commands and required service setup. A successful hosted CI run can only be recorded once the branch is published and the run is observed. Until then, distinguish locally validated configuration from hosted execution.

**Learning focus:** Reproducible verification, what each check proves, and the difference between writing a workflow and observing it pass.

**Evidence:** Not started.

## 8. S1-06 — Reproduce and review

**Outcome:** The setup guide matches reality and the next stage can rely on the foundation.

**Plan:** Verify startup from a clean, non-destructive setup or isolated checkout/environment; run the local checks; inspect configuration and migration instructions; record limitations; review the diff/history and update the README. Then prepare the Stage 2 task breakdown using what we learned.

**Completion checks:** A documented start/verify/stop procedure works; the UI-to-API path and dependency failure behavior are demonstrated; completion evidence exists for preceding tasks. If remote publication has not happened, explicitly record hosted CI execution as pending rather than claiming it passed.

**Learning focus:** Developer experience, reproducibility, stage review, and adjusting the next plan using evidence.

**Evidence:** Not started.

## 9. Completion review

Complete this section after implementation. Record achieved exit evidence, remaining limitations, learning notes, and the next stage's ready task. No implementation task is complete merely because this breakdown exists.
