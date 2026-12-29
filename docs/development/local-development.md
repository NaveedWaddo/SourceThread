# Local development

Updated on Windows/PowerShell on 10 November 2026 for S1-04. Run commands from the repository root. The backend uses an isolated PostgreSQL container; the frontend has a development-only connection view and a same-origin API route. S1-03 is merged; S1-04 changes remain local for owner review and are not yet available from a fresh remote clone.

This is the canonical whole-repository setup guide. The root README points here; [frontend](../../apps/web/README.md) and [backend](../../apps/backend/README.md) READMEs provide short component references. Keep machine prerequisites and cross-service setup here instead of maintaining three full copies.

## Before setup: obtain the code

Install Git and clone the repository into a new directory, or use your existing checkout:

```sh
git clone https://github.com/NaveedWaddo/SourceThread.git
cd SourceThread
```

Use `main`, the repository's default integration branch. [Scaffold PR #2](https://github.com/NaveedWaddo/SourceThread/pull/2) and [database PR #3](https://github.com/NaveedWaddo/SourceThread/pull/3) record completed integration. S1-04 is on `codex/s1-04-api-connection` locally; use its PR branch once published to review it before merge. Do not switch branches over unrelated uncommitted work.

A contributor's sequence is: clone → select pinned tools → install locked dependencies → configure only the needed settings → start processes → run checks. Generic commands should work on other platforms with compatible tools, but only Windows has been validated so far; clean-machine reproduction belongs to S1-06.

## 1. Select the pinned tools

| Tool | Version | Repository declaration |
| --- | --- | --- |
| Node.js | 24.22.2 | `apps/web/.node-version`, package engines |
| pnpm | 12.18.0 | `apps/web/package.json` |
| uv | 0.13.7 | `apps/backend/pyproject.toml` |
| CPython | 3.13.18, standard GIL build | `apps/backend/.python-version` |

Use your version manager or official releases to install these versions. Node and pnpm engines are enforced; uv requires its declared version and manages Python separately from the machine's existing Anaconda environment. Tool installation is separate from application dependency installation.

For routine startup, `dev.ps1` selects these tools automatically. The following manual PATH setup is only needed for direct `pnpm`/`uv` commands such as individual checks. On the owner's current machine, S1-02 installed isolated tools under `%LOCALAPPDATA%\SourceThread\tools`. Activate them in a terminal with:

```powershell
$sourceThreadTools = Join-Path $env:LOCALAPPDATA 'SourceThread\tools'
$sourceThreadToolPaths = @(
    (Join-Path $sourceThreadTools 'node-v24.22.2-win-x64'),
    (Join-Path $sourceThreadTools 'pnpm-12.18.0\node_modules\.bin'),
    (Join-Path $sourceThreadTools 'uv-0.13.7')
)
foreach ($toolPath in $sourceThreadToolPaths) {
    if (-not (Test-Path -LiteralPath $toolPath)) {
        throw "Missing pinned tool directory: $toolPath. Install the selected tools before continuing."
    }
}
$env:PATH = ($sourceThreadToolPaths -join ';') + ';' + $env:PATH
node --version
pnpm --version
uv --version
```

This changes only the current terminal's PATH. These paths are machine setup, not files to commit or a bootstrap script for a new machine. For another machine, install matching tools first using the [Node release](https://nodejs.org/en/blog/release/v24.22.2), [pnpm package](https://www.npmjs.com/package/pnpm/v/12.18.0), and [uv release](https://github.com/astral-sh/uv/releases/tag/0.13.7). Fresh-machine automation and CI are later foundation tasks.

Check the version output against the table before continuing; do not assume a PATH change selected the right executable. During the onboarding follow-up, the earlier user-local directory was missing and the shell selected older global tools. The pinned local Node/pnpm/uv installations were restored without changing the global installations. The guard above now fails clearly if those local directories are absent again.

## 2. Install application dependencies

### Single-command development (Windows)

Complete the initial tool and relevant `.env` setup once. From the repository root, choose one startup mode:

```powershell
.\dev.ps1 -Service frontend # Frontend only; no uv, Docker or model credentials required
.\dev.ps1 -Service backend  # API only; no Node/pnpm required
.\dev.ps1 -AllowPaidModels  # Full app: API, frontend, storage and all workers
```

Use separate terminals for the two component commands, or one terminal for full-app mode. Do not run both approaches together on the same ports. No manual `$env:PATH` or `$uv` assignment is needed. Paths resolve from the script directory, so `& E:\Project\SourceThread\dev.ps1 -Service frontend` also works from elsewhere. The script restores the terminal's PATH and working directory when it exits.

Frontend-only mode starts Next.js; API-backed pages still require the backend. Backend-only mode starts Uvicorn with reload and the Windows selector loop; start PostgreSQL and apply migrations separately for database-backed endpoints. Neither component mode starts workers, so uploaded sources/questions will remain queued without separately running workers. Full-app mode is the recommended option for using the complete product; configure Azure and start Docker Desktop first. Use `-Check` with either component to check its required tool versions without installing dependencies or starting services. `-Check` without a service retains full configuration/port validation.

The launcher selects the pinned user-local tools when available (otherwise your PATH), verifies versions, installs locked backend/frontend dependencies, starts PostgreSQL/Chroma, applies pending **development** migrations and initializes graph tables. It then starts API reload, Next.js development mode, ingestion, indexing and answer workers. It waits for API/web readiness before starting workers. Existing queued work may trigger paid Azure calls immediately; `-AllowPaidModels` is required for this reason. No automatic retry/backfill of failed indexing jobs is added.

Open `http://localhost:3000/collections`. Keep the launcher terminal open. **Ctrl+C** stops only that launcher's API, frontend, workers and their descendants. A child process failure stops the rest and reports its log location. Existing processes on ports 3000/8000 cause startup to fail instead of being killed. PostgreSQL and Chroma remain running; to stop storage later without deleting data:

```powershell
docker compose --env-file infra/.env -f infra/compose.yaml stop db chroma
```

Logs are in ignored `.dev/logs/<startup-time>/` (`api.log`, `web.log`, `ingestion.log`, `indexing.log`, `answers.log`). Worker code does not auto-reload; restart the command after changing worker code. The launcher is for local Windows development, not production deployment. Manual component commands below remain available. If PowerShell blocks local scripts, use `powershell -ExecutionPolicy Bypass -File .\dev.ps1 -AllowPaidModels` for that invocation only; do not change machine-wide policy.

The collection workspace uses conversations on the left, chat in the center, and collection documents on the right at wide desktop widths. Smaller screens use panel buttons. User messages align right and assistant answers left; the composer stays below the scrollable history. Upload/import, source actions, passage search and collection settings are in the document panel. Documents remain shared across the collection. Source processing and question availability refresh automatically; this UI change adds no backend endpoints or source-selection policy.

### Manual dependency installation

```powershell
uv python install 3.13.18 --no-bin
uv sync --project apps/backend --locked
pnpm --dir apps/web install --frozen-lockfile
uv run --project apps/backend python --version
```

Commit both lockfiles with their manifests. Frozen/locked installs must fail if dependency declarations and their locks disagree; update a lock deliberately when changing dependencies. Do not delete a lockfile to work around an unexplained error.

On Windows, uv can report that it is copying files because its cache and project are on different drives. This fallback is safe; `--link-mode copy` makes that choice explicit if desired.

The backend requires `DATABASE_URL`, supplied through process environment or `apps/backend/.env`. Use `apps/backend/.env.example` as a reference; preserve existing local settings. Never commit real configuration or credentials.

The frontend's server-only `API_ORIGIN` defaults to `http://127.0.0.1:8000`. For a different API port/origin, set it in `apps/web/.env.local` (see `.env.example`) or the web process environment and restart Next.js. Preserve existing settings; process variables take precedence over dotenv files. Use an HTTP(S) origin without credentials, path, query, or fragment. The browser always calls its own relative `/api/v1/health/ready` URL, so no browser CORS configuration is needed. Do not use `NEXT_PUBLIC_API_ORIGIN`. The starter page itself still runs without the API.

Backend defaults: `APP_ENV=development`, `LOG_LEVEL=INFO`. Process environment overrides the backend project's `.env`, which overrides defaults. The editable development installation resolves this dotenv file relative to the backend source layout, independently of the terminal's working directory. Packaged deployment configuration must use explicit environment/secrets configuration in its own task.

### Configure and start PostgreSQL

Install Docker Desktop or a compatible Docker Engine with Compose. On this Windows machine, start Docker Desktop with Linux containers. Check `docker version` and `docker compose version`; both client and server must be available. Verification used Docker Engine 29.9.3 and Compose 5.7.0, not a claimed minimum version requirement.

1. Copy `infra/.env.example` to `infra/.env` only if it does not exist. Supply a generated password in `POSTGRES_PASSWORD`; retain port 5433 unless it is occupied.
2. Set `DATABASE_URL` in `apps/backend/.env` to `postgresql+psycopg://sourcethread:YOUR_PASSWORD@127.0.0.1:5433/sourcethread`. Use the same password, URL-encoding special characters. A randomly generated hexadecimal password avoids URL punctuation. Keep both files private.
3. Confirm there is no unrelated listener on the chosen port. Changing it requires both the Compose setting and backend URL to agree. Do not stop another database to free a port.
4. Start and migrate using the commands below. The current owner's local ignored files were configured during S1-03; do not overwrite them merely to repeat setup.

```powershell
# Validate without displaying expanded secrets.
docker compose --env-file infra/.env -f infra/compose.yaml config --quiet
docker compose --env-file infra/.env -f infra/compose.yaml up -d --wait --wait-timeout 90 db
uv run --project apps/backend alembic -c apps/backend/alembic.ini upgrade head
uv run --project apps/backend alembic -c apps/backend/alembic.ini current
```

Expected revision is `0009_question_admission (head)`. Stop existing workers before upgrading and restart with the updated code. In a collection, upload a UTF-8 text file (256 KiB) or a text-based PDF (4 MiB, 150 pages), or enter a public HTTP(S) page URL. The worker needs outbound IPv4 connectivity for web imports. Search shows file lines, PDF pages or lines in the saved web text. The source list offers retry after failure, refresh for a saved page, and confirmed deletion.

S4-01 question admission can be inspected in the backend development `/docs` page. Sign in using `POST /api/v1/auth/login`, authorize with the returned bearer token, then submit `{"question":"What does this document explain?"}` to `POST /api/v1/collections/{collection_id}/questions` with a UUID `Idempotency-Key` header. New submissions return 201 and an `accepted` run. Resending the same body and key returns 200 and the same run ID. Use `GET /api/v1/me/question-allowance` to inspect usage or `GET /api/v1/collections/{collection_id}/questions/{run_id}` to reopen the accepted question.

The default is five accepted questions per day across all collections, resetting at midnight India time. Set `DAILY_QUESTION_LIMIT` in the backend environment and restart the API to change it. New submissions over the allowance receive 429 with the reset time. The question UI and answer generation follow in later Stage 4 tasks. Run the focused database check with `uv run --project apps/backend --locked python apps/backend/scripts/check_database.py --questions-only`.

The project is `sourcethread`, the service is `db`, and the named volume is `sourcethread_postgres_data`. The database binds only to `127.0.0.1:5433`. PostgreSQL 18 stores major-specific data beneath the mounted `/var/lib/postgresql` directory. The image is pinned by tag and verified digest. The official image's bootstrap role is a superuser inside this isolated development container; production migration/runtime privilege separation remains deployment work.

Changing `POSTGRES_PASSWORD` in the env file does not rotate the password in an initialized volume. Stop/start preserves data; never reset the volume as a routine credential fix. Do not paste expanded Compose output or env-file contents into logs/issues.

```powershell
# Ordinary stop/start retains the named volume and all data.
docker compose --env-file infra/.env -f infra/compose.yaml stop db
docker compose --env-file infra/.env -f infra/compose.yaml up -d --wait db
```

There is no automatic destructive reset command. Existing native PostgreSQL installations are not used or changed.

### Sign in to private collections

Install the updated backend lockfile (`uv sync --project apps/backend --locked`), run the PostgreSQL migration above (`alembic upgrade head`), and start the API and web app. Open [private collections](http://localhost:3000/collections) and choose **Create account**. Use a username and a password of 15–128 characters. Save the recovery code in a password manager, then sign in.

FastAPI verifies credentials locally. Sessions expire after seven days and sign-out revokes the current session. **Forgot password?** accepts the saved recovery code, changes the password, revokes all sessions for that account and issues a replacement code. Existing collection ownership stays attached to its original account ID. Historical external accounts are never automatically claimed by a matching username.

For the manual check, create and rename a collection as account A and copy its open-page URL. Sign out, sign in as B, and open that URL. B should see “Collection not found” and only B’s collections in the list. Signing back in as A should restore A’s collection.

## 3. Start the processes

Check that ports 3000 and 8000 are available. Do not stop unrelated programs to free them. In separate terminals, with the pinned tools active:

```powershell
# Terminal 1: frontend
pnpm --dir apps/web dev
```

```powershell
# Terminal 2: API
uv run --project apps/backend uvicorn sourcethread.main:app --reload --reload-dir apps/backend/src --host 127.0.0.1 --port 8000 --loop asyncio:SelectorEventLoop --no-access-log
```

Open [the local frontend](http://localhost:3000). Select **Open my collections** to sign in or create a local account.

In a third terminal, start the ingestion worker after applying migrations:

```powershell
uv run --project apps/backend --locked python -m sourcethread.worker
```

With the worker stopped, uploads stay **Queued**. Run with `--once` to handle one available job. Refresh the collection to see the extracted passage count. If a worker stops mid-job, another worker can reclaim it after 30 seconds. Three abandoned attempts or an integrity failure mark the job **Processing failed**.

Follow its development-only connection-check link, or open [the connection page](http://localhost:3000/dev/connection). Click **Check connection** to request real API/database readiness. The page makes no automatic requests. It distinguishes ready, database/schema not ready, unreachable API, timeout, and unexpected response; failures offer **Retry**. The view returns 404 in production, while the health forwarding route remains available.

The API binds only to loopback. `--no-access-log` disables Uvicorn's raw URL logging; the application supplies structured request diagnostics with route templates and request IDs instead. Startup/server lifecycle messages remain plain Uvicorn logs. Streaming errors after headers have been sent need additional recovery/diagnostic design when streaming is implemented; this skeleton is not that implementation.

Development API documentation is at [Swagger UI](http://127.0.0.1:8000/docs). Documentation/OpenAPI routes are disabled when `APP_ENV=production`; this setting alone does not make a production deployment. Stop each process with Ctrl+C in its terminal.

Psycopg's async connections cannot use Windows' Proactor loop. The explicit `--loop asyncio:SelectorEventLoop` works with the selected Uvicorn and keeps this choice local to the server process. Use it for both reload and non-reload startup. Database tests select the same compatible loop.

## 4. Check the running API

```powershell
$healthResponse = Invoke-WebRequest http://127.0.0.1:8000/api/v1/health/live
$healthResponse.StatusCode
$healthResponse.Content
$healthResponse.Headers['X-Request-ID']
```

Expected status: `200`. Expected JSON:

```json
{"status":"ok","service":"sourcethread-api"}
```

Each request receives a fresh UUID in `X-Request-ID`, also present in its JSON request log. An incoming ID is deliberately ignored. Liveness makes no dependency call.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/ready
```

After migration, readiness returns HTTP 200 with `{"status":"ready","checks":{"database":"ok","schema":"ok"}}`. A database outage/timeout returns 503 with `database: unavailable`; a reachable but unmigrated database returns `schema: missing`; a different revision returns `schema: revision_mismatch`. PowerShell treats 503 as an error response. These checks never apply migrations. Recovery does not require an API restart.

Missing/malformed `DATABASE_URL`, invalid `APP_ENV`, or invalid `LOG_LEVEL` prevents startup with sanitized field diagnostics. Valid configuration pointing at a temporarily unavailable database still allows startup and liveness. Initial waits are bounded by a five-second readiness deadline, one-second pool acquisition, two-second connection/statement limits, and a one-second lock limit. These are conservative failure bounds, not performance benchmark results. Revision matching is not a complete schema-drift audit.

To check the same-origin path while Next.js is running:

```powershell
Invoke-RestMethod http://localhost:3000/api/v1/health/ready
```

A valid 200/503 readiness body and backend request ID are preserved. API connection failure becomes safe JSON with HTTP 502, unexpected upstream content becomes 502, and a seven-second upstream deadline becomes 504. The browser helper has a ten-second outer bound. See the [full forwarding contract](../design/foundation.md#s1-04-forwarding-contract).

## 5. Run checks

Run the aggregate commands for review and, later, CI:

```sh
pnpm --dir apps/web check
uv run --project apps/backend --locked python apps/backend/scripts/check.py
```

The frontend runs ESLint, generated route types/TypeScript, 24 focused contract/fetch tests, and a production build. During edits, `pnpm --dir apps/web check:quick` skips the build. The backend runs Ruff lint, Ruff formatting verification, mypy, and pytest with the same Python interpreter selected by uv. Both stop on failure, return a nonzero exit status, and do not automatically rewrite source. Generated types/caches/build output are normal side effects. No new task-runner dependency is required.

Use individual commands to diagnose a failure rather than rerunning every check after every small edit:

```powershell
pnpm --dir apps/web lint
pnpm --dir apps/web typecheck
pnpm --dir apps/web test
pnpm --dir apps/web build

uv run --project apps/backend ruff check --config apps/backend/pyproject.toml apps/backend
uv run --project apps/backend ruff format --check --config apps/backend/pyproject.toml apps/backend
uv run --project apps/backend mypy --config-file apps/backend/pyproject.toml apps/backend/src apps/backend/scripts apps/backend/migrations
uv run --project apps/backend pytest -c apps/backend/pyproject.toml apps/backend/tests
```

S1-03 fast backend checks passed with 22 tests; they supply synthetic configuration and need no live database. S1-04 changes only the frontend and documentation, with fresh frontend and real API integration checks recorded in the stage tracker. No hosted CI has been configured or run.

### Frontend HTTP verification

```powershell
# Production Next route, controlled upstream fixtures; no backend/database required
pnpm --dir apps/web check:http

# Also test real FastAPI + migrated database, then owned API stop/restart recovery
pnpm --dir apps/web check:http --real-api
```

Both commands build into ignored `.next-http-check`, start their own servers on temporary loopback ports, and stop only those processes. The second command requires `uv sync`, backend configuration, and an already running/migrated database; it performs read-only readiness queries and never resets or stops the database. It starts its own Uvicorn process, so your API on port 8000 need not be running. Failed prerequisites fail the command; default fixture-only mode explicitly reports that real API checks were not requested.

The fixture checks cover all readiness variants, invalid JSON/HTML, contradictory status, redirects, timeout, backend outage/recovery, safe header/body handling, the production page's 404, and absence of the internal origin from client bundles. The real API check restarts only its owned API and proves recovery through the unchanged web server. Neither proves browser rendering or React interaction correctness.

Run one check/build command at a time. The HTTP output directory avoids replacing a developer server's `.next` build; Next still adjusts shared type-reference files during build. The script restores its own generated changes afterward and preserves concurrent edits if detected. Avoid concurrent source/type-generation edits during that build. The normal aggregate check uses `.next`; stop the development frontend before that production build.

### Real-database verification

After the Compose database is healthy, run:

```powershell
uv run --project apps/backend --locked python apps/backend/scripts/check_database.py
# Additionally tests outage/recovery and persistence; coordinate this brief interruption:
uv run --project apps/backend --locked python apps/backend/scripts/check_database.py --restart-service
```

The script checks the local Docker context, project/service labels, loopback mapping, and running-container configuration before deriving credentials internally from Compose. It ignores arbitrary backend connection URLs as test targets. It creates a unique `st_test_...` database, runs migration/readiness checks there, and removes only that database afterward. Destructive schema scenarios never run against the development database. Missing prerequisites or cleanup failures produce a nonzero exit; a retained disposable database name is reported if cleanup fails.

Checks cover missing/current/mismatched revisions, repeated upgrade, downgrade/re-upgrade on an empty schema, refusal to downgrade a populated schema, preserving unmanaged/checkpoint-fixture objects during autogeneration, query timeout cleanup, and recovery. With `--restart-service`, the script stops only the project `db` service and restarts it in a finally block, then checks readiness and a persisted synthetic marker. Do not run concurrent database suites or use the restart flag during active project work. No volume is deleted.

### Manual checks for the owner

The owner requested script-first verification to conserve tokens. The agent must not open a browser or run browser automation unless explicitly asked. Static checks cannot establish appearance or end-to-end user behavior. For the current skeleton:

1. Start the migrated database, then frontend and API in separate terminals using section 3.
2. Open `http://localhost:3000` yourself. Confirm the SourceThread heading and “Workspace in development” notice appear without a framework error overlay.
3. Narrow the browser window, then widen it. Confirm text is readable, cards fit, and there is no horizontal overflow.
4. Open `/dev/connection`, focus the button with the keyboard, and activate it. Confirm a ready result and request ID. During a request the button should be disabled and say “Checking…”; on a fast local response this state may be brief. Confirm status text is readable and announced by assistive technology if available.
5. Stop your API with Ctrl+C, then check again. Confirm an API-unreachable message and Retry. Restart the API and retry; it should recover without a page refresh. Do not stop unrelated services.
6. Leave the connection page during a request and return; confirm no stale result or error appears. Check this page at narrow and wide widths too.
7. Stop your web/API processes with Ctrl+C. Report the command, error text, and expected versus actual behavior if something fails; remove any secrets first.

These owner checks remain pending until the owner reports the result. The prior S1-02 browser inspection is historical evidence, not permission for future browser use. HTTP scripts and helper tests do not establish button rendering, keyboard usability, component cleanup, or layout correctness.

### Connection troubleshooting

- API unreachable: confirm the backend is running and `API_ORIGIN` matches its port. The browser-facing URL should still use the web origin.
- Database/schema not ready: the API is reachable; use the database troubleshooting below rather than changing CORS or retrying indefinitely.
- Unexpected response: confirm the origin points to FastAPI, not another server. HTML, redirects, and unsupported bodies are deliberately rejected.
- Origin validation failure: use only an HTTP(S) origin and restart Next.js; do not paste a credential-bearing URL into diagnostics.
- `/dev/connection` returns 404: expected under `next start`; use the development command for the UI. The HTTP check deliberately tests this production restriction.

### Database troubleshooting

- Docker unavailable: start the engine and select the intended local Linux-container context; do not switch to an unrelated remote database.
- Authentication failure after env changes: restore the matching local credential or deliberately rotate it inside PostgreSQL. Changing initialization variables cannot repair an existing volume.
- Schema missing/mismatch: check the configured database and `alembic current`, then apply the reviewed migrations. Do not stamp or delete data to force a green readiness response.
- Readiness unavailable with otherwise correct credentials on Windows: confirm the selector loop argument is present.
- Migration failure: check connectivity, role permissions, and schema contents. Driver errors are sanitized; unexpected schema contents are not automatically dropped.

## 6. Understand the implementation

| Location | Responsibility |
| --- | --- |
| `apps/web/src/app/page.tsx` | Honest starter page; no API calls |
| `apps/web/src/app/dev/connection/` | Development-only connection view, local state, explicit retries |
| `apps/web/src/app/api/v1/health/ready/route.ts` | Fixed same-origin forwarding endpoint |
| `apps/web/src/lib/health/` | Runtime response validation, bounded forwarding and browser requests |
| `apps/web/tests/`, `apps/web/scripts/check-http.mjs` | Helper correctness tests and real HTTP checks |
| `apps/web/src/app/layout.tsx`, `globals.css` | Shared document metadata and styling |
| `apps/backend/src/sourcethread/main.py` | ASGI entry point; validates startup settings |
| `apps/backend/src/sourcethread/application.py` | Import-safe factory and database resource lifecycle |
| `apps/backend/src/sourcethread/db/` | Async engine/session ownership, readiness, migration metadata |
| `apps/backend/migrations/` | Explicit synchronous schema migration lifecycle |
| `apps/backend/src/sourcethread/core/config.py` | Typed configuration and sanitized startup errors |
| `apps/backend/src/sourcethread/core/request_logging.py` | Request IDs, safe error responses, allowlisted logs |
| `apps/backend/src/sourcethread/api/health.py` | Liveness and dependency/schema readiness contracts |
| `apps/backend/tests/` | Configuration and API behavior checks |

The factory accepts settings and a logger explicitly. This keeps tests isolated without changing the process-wide root logger. A single module-level application is still exported for Uvicorn. Pure ASGI middleware was chosen so request tracking does not depend on a request-body buffering layer; later streaming behavior still needs its own tests.

The backend uses a `src` package and editable installation rather than adding paths manually at runtime. The frontend and backend have separate dependency graphs; a monorepo orchestrator would add little value for two independently started processes at this stage.

### Compatibility decisions

- React 19.3.1, Tailwind 4.3.5, and Next 16.4.5 resolve under Node 24.22.2. Exact versions are in the manifests and locks.
- TypeScript 6.0.3 fits typescript-eslint's declared `<6.1` range. ESLint 9.39.5 fits the installed React/import/accessibility plugins' declared major-version ranges; ESLint 10 would not. The registry marks ESLint 9 deprecated, so revisit this pin when the plugin stack supports 10. Do not suppress peer errors to make an upgrade appear compatible.
- FastAPI 0.162.2 resolves Starlette 1.10.0. Its TestClient prefers HTTPX2; `httpx2==2.16.0` avoids the legacy HTTPX fallback warning observed in the first test run. This is a development dependency, not a model-provider client decision.
- Next.js generates `apps/web/AGENTS.md` with a pointer to the installed framework documentation. It is retained for framework-specific maintenance guidance; owner review/commit instructions still apply.

These are dependency compatibility findings, not comparative performance results. Reconsider versions through explicit upgrades and relevant checks. No benchmark numbers or cloud/provider choices are implied.

## 7. Optional model integrations (S4-02a)

Run `uv sync --project apps/backend --locked`. Add these values to the ignored `apps/backend/.env`, preserving existing settings:

```dotenv
AI_AZURE_ENABLED=true
AI_AZURE_BASE_URL=https://sourcethread-dev-naveed.services.ai.azure.com/openai/v1/
AI_AZURE_API_KEY=YOUR_RESOURCE_KEY
AI_BEDROCK_ENABLED=true
AI_AWS_REGION=ap-southeast-2
AI_AWS_PROFILE=sourcethread-dev
AI_TIMEOUT_SECONDS=30
```

The Azure inference URL ends in `/openai/v1/`, not `/api/projects/sourcethread`. Keep the key in backend `.env` only. Providers default to disabled; existing API/ingestion startup does not require them.

`AI_AWS_PROFILE` selects an existing AWS SDK profile. For IAM Identity Center, use `aws configure sso --profile sourcethread-dev`, then `aws sso login --profile sourcethread-dev`. Use the SSO start URL/region from your AWS access portal; SSO's region can differ from Bedrock's region. The role needs `bedrock:InvokeModel`. Omit the profile setting to use the normal AWS credential chain, such as shell environment credentials or a deployed workload role. AWS credential environment variables must be exported in the shell; our dotenv loader does not export them to boto3.

For browser-based console sign-in, the owner's verified local setup uses a separate login profile and AWS's credential-process bridge (no additional Python dependency):

```powershell
aws login --profile sourcethread-login --region ap-southeast-2
aws configure set credential_process "aws configure export-credentials --profile sourcethread-login --format process" --profile sourcethread-dev
aws configure set region ap-southeast-2 --profile sourcethread-dev
```

Set `AI_BEDROCK_ENABLED=true` and `AI_AWS_PROFILE=sourcethread-dev` in the backend `.env`, then restart the API/workers. On later session expiry, repeat the first command. The SDK invokes the credential process internally; do not run/export its credential output into chat or repository files. This named profile leaves unrelated profiles unchanged. [AWS console-login and credential-process instructions](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html). Production should use an assigned workload role rather than this local browser session.

Offline configuration inspection (no credentials lookup or model calls):

```powershell
uv run --project apps/backend --locked python -m sourcethread.ai
# If uv is not on PATH:
& "$env:LOCALAPPDATA\SourceThread\tools\uv-0.13.7\uv.exe" run --project apps/backend --locked python -m sourcethread.ai
```

`configured` means local settings are valid, not that inference succeeded. The backend check script includes offline provider tests. The owner has approved bounded real development calls while monitoring Azure costs; a monetary cap is deferred.

Model entries live in `apps/backend/src/sourcethread/ai/models.json`. Add a new entry, verify adapter compatibility, then switch the default; retain old entries for rollback. Azure targets are deployment names; Bedrock targets are model/inference-profile IDs. Configured Azure versions document the deployment and do not control its remote auto-upgrade policy. Embedding model/dimension changes require a new index generation.

Workers call `ModelRuntime.generate()` or `embed()` inside an async context manager. These are billable operations; question submission queues execution by the separate answer worker below. Results distinguish completion, truncation and blocking. SDK retries/fallback are disabled. Bedrock runs off the event loop, but cancelling its await cannot cancel an already-sent request. Await outstanding work before closing the runtime. SDK timeouts are network-wait limits, not workflow deadlines.

References: [Azure v1 endpoints](https://learn.microsoft.com/en-us/azure/foundry/openai/api-version-lifecycle), [Bedrock Converse](https://docs.aws.amazon.com/boto3/latest/reference/services/bedrock-runtime/client/converse.html).

## 8. Hybrid source indexing (S4-02b)

Extraction and retrieval indexing are separate jobs. The existing ingestion worker saves passages and queues their collection for indexing. Existing sources need an explicit backfill. The search UI uses PostgreSQL keyword search; the answer worker uses hybrid retrieval. Historical `accepted` questions remain unscheduled; new questions are queued.

From the repository root, synchronize dependencies, start local storage, and migrate before starting the API or ingestion worker:

```powershell
uv sync --project apps/backend --locked
docker compose --env-file infra/.env -f infra/compose.yaml up -d db chroma
uv run --project apps/backend --locked alembic -c apps/backend/alembic.ini upgrade head
```

Chroma is pinned to 1.5.9 and persists in `sourcethread_chroma_data` at container `/data`. It binds only to `127.0.0.1:8001`; it has no public authentication and must stay local. If changing the port, set `CHROMA_PORT` in `infra/.env` and matching `INDEX_CHROMA_PORT` in `apps/backend/.env`. No frontend access to Chroma is needed. `INDEX_MAX_PASSAGES` defaults to 5,000 per collection, an operational guard rather than a measured capacity.

Configure the Azure resource endpoint/key as in section 7. Enqueueing is free of inference and repeatable; it schedules missing, failed or configuration-incompatible indexes:

```powershell
uv run --project apps/backend --locked python -m sourcethread.indexing enqueue --collection <COLLECTION_UUID>
# Explicit bulk backfill instead:
uv run --project apps/backend --locked python -m sourcethread.indexing enqueue --all
```

Use `--rebuild` with enqueue to rebuild a ready index, for example after losing Chroma data. Compatible unchanged passage vectors are reused where available. Changing the embedding deployment/version/dimensions creates a different index identity. Keep catalog versions consistent with Azure deployment upgrades; remote version changes are not automatically detected.

**Billable operation:** with `AI_AZURE_ENABLED=true` and the resource endpoint/key configured, run:

```powershell
uv run --project apps/backend --locked python -m sourcethread.indexing work --allow-paid-embeddings --once
```

`--once` attempts at most one queued collection, which can require multiple embedding calls. Omit it only when deliberately running a continuous worker. Batches contain at most 32 passages; each passage is capped at 8,000 UTF-8 bytes, a conservative token bound for the selected embedding tokenizer. Oversized passages fail without truncating citation text. Logs report generation IDs, embedded/reused counts, provider-reported input tokens and elapsed time, not document text. A crash after a provider accepts a batch can cause another billed call on recovery; partial failed generations are not a durable embedding cache. There is no monetary spending cap yet.

Inspect `GET /api/v1/collections/{collection_id}/index` with the owner's bearer token for `not_indexed`, `queued`, `processing`, `ready` or `failed`. This is separate from each source's extraction status. Only a complete, current generation can be used for future hybrid search; an older pointer retained during rebuilding is for vector reuse. Failed jobs require explicit enqueue; abandoned leases are recoverable with a maximum of three attempts.

Source deletion immediately invalidates the collection and clears its lexical snapshots. External vectors are removed asynchronously by worker cleanup or this non-inference command (at most 20 generation tombstones per invocation):

```powershell
uv run --project apps/backend --locked python -m sourcethread.indexing cleanup
# Focused local storage contracts; synthetic embeddings, no cloud credentials/calls:
uv run --project apps/backend --locked python apps/backend/scripts/check_database.py --indexing-only
```

Cleanup keeps small generation tombstones and can run repeatedly to catch late writes from expired workers. Stop workers and finish external cleanup before downgrading migration `0010_hybrid_indexing`; a database downgrade cannot remove Chroma data by itself. The focused check uses a disposable PostgreSQL database and uniquely named Chroma collections, removes its test resources, and leaves development schemas unchanged. If `uv` is stored in a PowerShell variable, invoke it with `& $uv`, not `$uv run`.

### Inspect hybrid retrieval (S4-02c)

Once your collection index is `ready`, inspect citation-ready evidence from the repository root:

```powershell
uv run --project apps/backend --locked python -m sourcethread.retrieval --username <USERNAME> --collection <COLLECTION_UUID> --allow-paid-embeddings
```

The command prompts for a question, uses one real Azure query-embedding request, searches Chroma/BM25, fuses rankings, and outputs JSON with passage text, source locations, generation/revision, ranks and input-token usage. It returns at most six whole passages within 8,000 characters. Question input allows up to 4,000 characters and 8,000 UTF-8 bytes. These are adjustable initial code limits in `retrieval/contracts.py` and `retrieval/ranking.py`, not measured optimal settings. An empty ready collection makes no embedding call. It does not generate an answer.

This is a trusted local-operator command using database access; `--username` selects ownership scope and is not a public authentication mechanism. It does not create question runs or consume the daily allowance. Public users will reach hybrid retrieval through admitted question execution in S4-02d. The ordinary search page remains keyword-only.

`index_not_ready` means extraction/indexing is pending or failed. `index_incompatible_rebuild_required` requires enqueueing and rebuilding with the current embedding configuration. `index_changed_retry_required` means refresh/deletion invalidated the searched generation; wait for indexing and retry explicitly. A Chroma failure fails hybrid retrieval rather than silently switching search modes. Ranked neighbours, including their RRF scores, do not prove that a question is answerable.

Use `check_database.py --indexing-only` for the focused non-cloud indexing/retrieval checks. The following separate opt-in check makes **one sample-indexing batch and three real query-embedding calls**; it creates and removes its own test database/vector collections:

```powershell
uv run --project apps/backend --locked python apps/backend/scripts/check_database.py --live-retrieval
```

On 24 November the owner approved real development calls while monitoring Azure costs, with a monetary cap deferred. Requests remain bounded and SDK retries disabled. Normal `check.py` tests never invoke live providers. For this adapter, use `https://<resource>.services.ai.azure.com/openai/v1/`, not the Foundry `/api/projects/<project>` URL.

## 9. Cited answers and polling (S4-02d / initial S4-03)

From the repository root, with PostgreSQL/Chroma running, stop old application/worker processes before updating. These commands use the existing local uv installation; replace `& $uv` with `uv` if it is on your PATH:

```powershell
$uv = "$env:LOCALAPPDATA\SourceThread\tools\uv-0.13.7\uv.exe"
& $uv sync --project apps/backend --locked
& $uv run --project apps/backend --locked alembic -c apps/backend/alembic.ini upgrade head
& $uv run --project apps/backend --locked python -m sourcethread.answers setup
```

The migration adds execution fields to question records. `answers setup` initializes LangGraph-owned tables in the separate `graph` schema; it is safe to repeat and makes no model calls. Neither command generates answers. Do not downgrade after creating execution records; the downgrade deliberately refuses to discard them.

Start the frontend/API as described earlier. Keep ingestion and indexing workers running while adding sources. In an additional terminal, start answer processing:

```powershell
$uv = "$env:LOCALAPPDATA\SourceThread\tools\uv-0.13.7\uv.exe"
& $uv run --project apps/backend --locked python -m sourcethread.answers work --allow-paid-generation
```

This continuously processes queued questions and **makes paid query-embedding and generation requests**. Add `--once` to attempt at most one queued/expired run, or press Ctrl+C to stop. Stopping does not remove queued work. Configure Azure as in section 7; the catalog currently selects `gpt-5.4-mini`. The API/frontend alone do not run the graph. If status stays “Waiting for processing”, verify the answer worker is running; if indexing is incomplete, run the indexing worker first.

Open a collection, wait for its index to be ready, then reload and use **Conversations with your sources**. Each accepted question uses one of five daily uses, resetting at midnight India time; failed executions still count. The browser polls active runs, saves the request key before sending, and can retry an uncertain submission without counting twice. Saved conversations and follow-ups are described below. SSE remains deferred.

Answers have expandable source passages. Successful refresh/deletion invalidates affected saved answers; failed refresh keeps the previous usable version. Interrupted generation with an unknown result is not automatically repeated. A saved model result can resume validation after lease expiry without another generation call. Initial bounds are six passages/8,000 evidence characters, 2,048 output tokens and a four-minute workflow deadline; model/network timeout is separately configured by `AI_TIMEOUT_SECONDS`.

Focused optional verification uses disposable storage and removes test data:

```powershell
& $uv run --project apps/backend --locked python apps/backend/scripts/check_database.py --answers-only
# BILLABLE: one indexing batch, two query embeddings and two real generations:
& $uv run --project apps/backend --locked python apps/backend/scripts/check_database.py --live-answers
```

Owner manual checklist (pending): ask an answerable question; inspect its citation; reload during processing; ask an unrelated question; delete/refresh a used source and verify the answer is invalidated after reload. Lint, API tests and builds do not verify visual behavior.

### Saved conversations and follow-ups (S4-04)

Stop API/answer workers before upgrading to migration `0012_conversations`:

```powershell
& $uv run --project apps/backend --locked alembic -c apps/backend/alembic.ini upgrade head
```

No new service, model deployment or environment variable is required. Each existing question becomes a separate conversation without being executed again. New conversations are saved when their first question is accepted. Select a saved conversation to reopen its history; **Load older questions** pages through earlier turns. The last selection is remembered in the same browser tab, while history itself is stored in PostgreSQL and accessible after signing in elsewhere.

Only one question can be queued/running per conversation. Follow-ups cost one daily use; reopening/paging history costs none. Up to three recent, still-valid completed answers provide context; fresh hybrid retrieval supplies the actual evidence for each new answer. Invalidated answers remain visible as failures in history and are excluded from model context. Context is bounded, so restate a topic explicitly if it falls outside recent turns. SSE, renaming/deleting conversations and long-term memory remain deferred.

`check_database.py --questions-only` now includes history ownership, pagination, legacy migration, concurrency and context invalidation checks. `--live-conversations` is an optional **billable** synthetic check: one indexing batch, two query embeddings and two generations, including a follow-up. Manual checks pending: start two conversations, switch/reload/reopen them, ask a pronoun-based follow-up, and verify deletion invalidates the relevant saved answer.

### Recovering from failures (S4-05)

Failed answers distinguish model access, model limits, timeout/unknown outcome, changed sources and invalid output. **Use question again** only fills the composer; submitting it is a new question and consumes another daily use. **Retry same submission** preserves its original request key, including through session expiry, so an unconfirmed request is not charged twice. Session expiry hides the workspace and stops polling until sign-in.

For failed indexing, review document extraction first. The application owner must fix the reported worker/configuration problem and explicitly run the indexing `enqueue --collection <COLLECTION_UUID>` command in section 8; then keep the indexing worker running. **Check readiness** refreshes availability without scheduling a new paid job. Model access failures require checking the existing deployment, credentials and permissions; restarting a failed answer does not repair model access. No new migration or environment setting is needed for this change.

Manual checks pending: on a failed answer, verify **Use question again** fills the composer without submitting or consuming quota; verify **View documents** works on narrow and wide screens; sign out in another tab and refresh question status, then confirm the sign-in prompt replaces the workspace. Reopen the same collection after sign-in to retry any unconfirmed submission.

### Live answer updates and Stop (S5-01/02)

Stop the API and answer workers, then apply the new migration before restarting:

```powershell
$uv = "$env:LOCALAPPDATA\SourceThread\tools\uv-0.13.7\uv.exe"
& $uv run --project apps/backend --locked alembic -c apps/backend/alembic.ini upgrade head
```

The unified development launcher also applies migration `0013_question_cancellation` on startup. No new services, credentials or model deployments are required. Active answers now use SSE for progress and the validated final answer; source readiness still refreshes separately. A disconnected stream reconnects to current state without submitting another question. After repeated connection failures, use **Refresh status**. Leaving a chat does not stop its worker.

**Stop response** cancels a queued/running answer. The question remains in history and daily usage; requests already sent to a provider may still be billed. If completion won the race, its completed answer remains. The control is safe to retry if its response is lost. Downgrading below 0013 is deliberately blocked while cancelled records exist.

Manual checks pending for these new features: ask a question and observe live phases/final citations; reload or switch away/back during processing; stop a queued or running answer and reopen it to confirm **Response stopped**; briefly disconnect networking and verify reconnect/manual refresh; sign out in another tab and verify the live workspace prompts for sign-in. Prior Stage 4 UI acceptance does not verify these new controls. Scripted checks: backend `check.py`, frontend `check:quick`, and disposable database `--answers-only`/`--questions-only` checks.

### Choosing an answer model (S5-03)

Use **Answer model** in the composer. GPT-5.4 mini remains the catalog default. Azure mini/nano and AWS Nova Micro/Lite appear when their generation entries and corresponding `AI_AZURE_ENABLED` / `AI_BEDROCK_ENABLED` flags are enabled. API and workers must use the same catalog and provider configuration. The menu does not test credentials or cloud permissions. Azure embeddings remain required for hybrid retrieval even when AWS generates the answer. To add a supported-provider model, add its deployment metadata to `apps/backend/src/sourcethread/ai/models.json` and restart API/workers; a new provider still requires an adapter.

Selection applies per submitted question, including follow-ups. Unconfirmed submissions keep their original model; their selector is locked until confirmed/rejected. Disabling a model prevents new admissions but does not prevent replaying an existing request key. Changing the same key to a different model returns a conflict. No automatic routing/fallback or new migration is introduced. Manual check: choose an Azure model, ask a question, then choose AWS for a follow-up and confirm each saved answer shows its own model/provider. Empty or unavailable choices should block new submissions without hiding existing history.

## 10. Review and commit

For future tasks, leave changes unstaged and uncommitted until the owner reviews and explicitly authorizes committing. Inspect tracked edits with `git diff`; new files need opening individually or reviewing in the editor's Source Control view because ordinary `git diff` does not show their contents.

S1-02 was committed and pushed by the owner as `3fe4fc1` (`feat(foundation): scaffold web and API applications`). A follow-up corrects the original pre-commit status notes. The owner separately authorized PR integration; this does not grant automatic commit or publication permission for subsequent tasks.

For each subsequent approved task, stage only its reviewed paths, inspect the staged diff, and commit with the task ID and validation in the body. Update the authoritative stage record with actual evidence. For example, the following are inspection commands, not a request to recommit S1-02:

```powershell
git status --short
git diff
git diff --cached --stat
git diff --cached
```

If staging reveals an unintended file, unstage that specific path with `git restore --staged -- <path>`; this preserves its working-tree contents. No push is included above.

After a reviewed commit, the next recommended step is publishing the topic branch and opening a PR, then merging after review. See the [remote publication sequence](../delivery/git-workflow.md#remote-publication-sequence); committing locally alone does not update GitHub.

Keep `.venv`, `node_modules`, `.next`, `.next-http-check`, caches, local `.env` files, and tool downloads out of Git. S1-03 is committed as `696cea9` and merged through PR #3. For S1-04, suggest `feat(web): connect frontend to API readiness`, including `S1-04` and validation in the body. Reviewed paths are `.gitignore`, `README.md`, `apps/web`, `docs/design/foundation.md`, `docs/delivery/roadmap.md`, `docs/delivery/stages/01-foundation.md`, `docs/delivery/stages/01-04-api-connection-review-plan.md`, and this guide. Inspect the changes before staging; ignored env files and caches must remain excluded. Recommend pushing `codex/s1-04-api-connection` and opening a PR to `main` after owner review/commit, then merging after review. These are recommendations, not publication authorization. S1-05 planning follows the review cycle.

### Investigating saved sources (S5-04a)

Enable **Investigate saved sources** beside the composer before submitting. The selected model can request up to two extra hybrid searches of this collection, then produce a cited answer or abstain. This uses one daily question; the additional model and embedding requests may increase cost and latency. Leave it unchecked for ordinary answering. There is no web browsing in this increment. Retry preserves the original mode and model; history shows the investigation mode and completed extra-search count.

No new migration, dependency or credential is required. Restart the API and answer worker after updating; worker code does not auto-reload. Manual checks pending: compare two documents with investigation enabled, inspect citations and search count, reopen the conversation, stop an investigation, then submit an ordinary question with the control unchecked. The existing full-app launcher starts all required processes.

### Saved cited reports (S5-05, first increment)

Apply migration `0014_saved_reports` before starting the updated API. The full-app launcher applies migrations; for separate startup, run from the repository root:

```powershell
$uv = "$env:LOCALAPPDATA\SourceThread\tools\uv-0.13.7\uv.exe"
& $uv run --project apps/backend --locked alembic -c apps/backend/alembic.ini upgrade head
```

Open an answered question and choose **Save as report**, then use **Saved reports** in the collection sidebar to open, rename or delete it. Saving makes no model call and consumes no question allowance. Reports use the original answer/citations; deleting or successfully refreshing a used source invalidates them on reload. Deleting a report keeps the conversation. No editing, export or longer report generation is included yet.

Focused offline check: `& $uv run --project apps/backend --locked python apps/backend/scripts/check_database.py --reports-only` (Docker/PostgreSQL required; disposable database, synthetic answers, no paid calls). Manual UI checks pending: save/retry, inspect citations, reopen after reload, rename/delete, verify the conversation remains, and refresh/delete a used source then reopen its report. Local migration status is recorded in the Stage 5 tracker; other developer databases still need the upgrade command above.

### Controlled memory (S5-06)

Use the full launcher or apply `0015_controlled_memory` with the upgrade command above and restart the API and answer worker. No extra credentials or services are needed. The existing `check_database.py --answers-only` check includes memory with synthetic models and disposable data. Start PostgreSQL and Chroma first.

Manual review — open **Memory** from Collections, save a preference while off, enable it, and ask a document question in a new chat. Check **Account memory included**, the answer style and citations. Edit the note, turn memory off and try a new question. The indicator should disappear while the note remains visible in settings. Delete it, reload, then confirm a second account cannot see it. Real questions use the normal allowance and provider calls.
