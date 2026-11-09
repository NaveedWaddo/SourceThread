# Local development

Validated on Windows/PowerShell on 9 November 2026 for S1-02. Run commands from the repository root. These instructions start two independent processes; they do not configure a database or connect the browser to the API yet.

This is the canonical whole-repository setup guide. The root README points here; [frontend](../../apps/web/README.md) and [backend](../../apps/backend/README.md) READMEs provide short component references. Keep machine prerequisites and cross-service setup here instead of maintaining three full copies.

## Before setup: obtain the code

Install Git and clone the repository into a new directory, or use your existing checkout:

```sh
git clone https://github.com/NaveedWaddo/SourceThread.git
cd SourceThread
```

Use a branch containing the implementation you intend to run. S1-02 is currently uncommitted on the owner's machine, so a fresh clone cannot obtain it yet. After the owner commits and publishes the feature branch, a contributor can use `git fetch origin` followed by `git switch --track origin/feat/foundation-scaffold` in a fresh checkout; after merge, use the repository's confirmed default branch. Do not switch branches over unrelated uncommitted work.

Once this work is published, a contributor's sequence is: clone → select pinned tools → install locked dependencies → configure only the needed settings → start processes → run checks. Generic commands should work on other platforms with compatible tools, but only Windows has been validated so far; clean-machine reproduction belongs to S1-06.

## 1. Select the pinned tools

| Tool | Version | Repository declaration |
| --- | --- | --- |
| Node.js | 24.22.2 | `apps/web/.node-version`, package engines |
| pnpm | 12.18.0 | `apps/web/package.json` |
| uv | 0.13.7 | `apps/backend/pyproject.toml` |
| CPython | 3.13.18, standard GIL build | `apps/backend/.python-version` |

Use your version manager or official releases to install these versions. Node and pnpm engines are enforced; uv requires its declared version and manages Python separately from the machine's existing Anaconda environment. Tool installation is separate from application dependency installation.

On the owner's current machine, S1-02 installed isolated tools under `%LOCALAPPDATA%\SourceThread\tools`. Activate them in **each new PowerShell terminal** with:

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

```powershell
uv python install 3.13.18 --no-bin
uv sync --project apps/backend --locked
pnpm --dir apps/web install --frozen-lockfile
uv run --project apps/backend python --version
```

Commit both lockfiles with their manifests. Frozen/locked installs must fail if dependency declarations and their locks disagree; update a lock deliberately when changing dependencies. Do not delete a lockfile to work around an unexplained error.

On Windows, uv can report that it is copying files because its cache and project are on different drives. This fallback is safe; `--link-mode copy` makes that choice explicit if desired.

No `.env` file is necessary for this task. Optional examples are `apps/backend/.env.example` and `apps/web/.env.example`. To customize, copy them to `apps/backend/.env` and `apps/web/.env.local` respectively; do not overwrite existing local files. Never commit real configuration or credentials.

Backend defaults: `APP_ENV=development`, `LOG_LEVEL=INFO`. Process environment overrides the backend project's `.env`, which overrides defaults. The editable development installation resolves this dotenv file relative to the backend source layout, independently of the terminal's working directory. Packaged deployment configuration must use explicit environment/secrets configuration in its own task.

## 3. Start the processes

Check that ports 3000 and 8000 are available. Do not stop unrelated programs to free them. In separate terminals, with the pinned tools active:

```powershell
# Terminal 1: frontend
pnpm --dir apps/web dev
```

```powershell
# Terminal 2: API
uv run --project apps/backend uvicorn sourcethread.main:app --reload --reload-dir apps/backend/src --host 127.0.0.1 --port 8000 --no-access-log
```

Open [the local frontend](http://localhost:3000). It clearly identifies itself as a workspace in development. No accounts, uploads, chat, or model integration exists yet.

The API binds only to loopback. `--no-access-log` disables Uvicorn's raw URL logging; the application supplies structured request diagnostics with route templates and request IDs instead. Startup/server lifecycle messages remain plain Uvicorn logs. Streaming errors after headers have been sent need additional recovery/diagnostic design when streaming is implemented; this skeleton is not that implementation.

Development API documentation is at [Swagger UI](http://127.0.0.1:8000/docs). Documentation/OpenAPI routes are disabled when `APP_ENV=production`; this setting alone does not make a production deployment. Stop each process with Ctrl+C in its terminal.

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

Each request receives a fresh UUID in `X-Request-ID`, also present in its JSON request log. An incoming ID is deliberately ignored. Liveness makes no dependency call. `/api/v1/health/ready` returns 404 until S1-03 implements readiness; do not treat it as available now.

Invalid `APP_ENV` or `LOG_LEVEL` makes startup fail with the affected field name and the example-file location, without printing the invalid value. There are no required database or model credentials in S1-02.

## 5. Run checks

Run the aggregate commands for review and, later, CI:

```sh
pnpm --dir apps/web check
uv run --project apps/backend --locked python apps/backend/scripts/check.py
```

The frontend runs ESLint, generated route types/TypeScript, and a production build. During edits, `pnpm --dir apps/web check:quick` skips the build. The backend runs Ruff lint, Ruff formatting verification, mypy, and pytest with the same Python interpreter selected by uv. Both stop on failure, return a nonzero exit status, and do not automatically rewrite source. Generated types/caches/build output are normal side effects. No new task-runner dependency is required.

Use individual commands to diagnose a failure rather than rerunning every check after every small edit:

```powershell
pnpm --dir apps/web lint
pnpm --dir apps/web typecheck
pnpm --dir apps/web build

uv run --project apps/backend ruff check --config apps/backend/pyproject.toml apps/backend
uv run --project apps/backend ruff format --check --config apps/backend/pyproject.toml apps/backend
uv run --project apps/backend mypy --config-file apps/backend/pyproject.toml apps/backend/src apps/backend/scripts
uv run --project apps/backend pytest -c apps/backend/pyproject.toml apps/backend/tests
```

All passed locally for S1-02; pytest reported 11 passing tests. The frontend check generates Next route types before invoking TypeScript. The frontend build produces a static starter route. No hosted CI has been configured or run.

### Manual checks for the owner

The owner requested script-first verification to conserve tokens. The agent must not open a browser or run browser automation unless explicitly asked. Static checks cannot establish appearance or end-to-end user behavior. For the current skeleton:

1. Start the frontend and API in separate terminals using section 3.
2. Open `http://localhost:3000` yourself. Confirm the SourceThread heading and “Workspace in development” notice appear without a framework error overlay.
3. Narrow the browser window, then widen it. Confirm text is readable, cards fit, and there is no horizontal overflow.
4. Use the API command in section 4. Confirm HTTP 200, the exact JSON, and a request ID. The automated backend tests already check these properties in-process; this manual check verifies your local server startup.
5. Stop both processes with Ctrl+C. Report the command, error text, and expected versus actual behavior if something fails; remove any secrets first.

These owner checks remain pending until the owner reports the result. The prior S1-02 browser inspection is historical evidence, not permission for future browser use. Future interactive changes will get an appropriately scoped manual checklist and meaningful automated tests.

### PostgreSQL status

There is no project Compose configuration, database connection, or migration runner yet. S1-03 will extend this guide with Docker prerequisites, placeholder configuration, database startup, migrations, readiness, and stop/start persistence checks. Do not run the future-contract database commands from the design document as if they were implemented. Application liveness currently works without PostgreSQL.

## 6. Understand the implementation

| Location | Responsibility |
| --- | --- |
| `apps/web/src/app/page.tsx` | Honest starter page; no API calls |
| `apps/web/src/app/layout.tsx`, `globals.css` | Shared document metadata and styling |
| `apps/backend/src/sourcethread/main.py` | Application factory and ASGI entry point |
| `apps/backend/src/sourcethread/core/config.py` | Typed configuration and sanitized startup errors |
| `apps/backend/src/sourcethread/core/request_logging.py` | Request IDs, safe error responses, allowlisted logs |
| `apps/backend/src/sourcethread/api/health.py` | Dependency-free liveness contract |
| `apps/backend/tests/` | Configuration and API behavior checks |

The factory accepts settings and a logger explicitly. This keeps tests isolated without changing the process-wide root logger. A single module-level application is still exported for Uvicorn. Pure ASGI middleware was chosen so request tracking does not depend on a request-body buffering layer; later streaming behavior still needs its own tests.

The backend uses a `src` package and editable installation rather than adding paths manually at runtime. The frontend and backend have separate dependency graphs; a monorepo orchestrator would add little value for two independently started processes at this stage.

### Compatibility decisions

- React 19.3.1, Tailwind 4.3.5, and Next 16.4.5 resolve under Node 24.22.2. Exact versions are in the manifests and locks.
- TypeScript 6.0.3 fits typescript-eslint's declared `<6.1` range. ESLint 9.39.5 fits the installed React/import/accessibility plugins' declared major-version ranges; ESLint 10 would not. The registry marks ESLint 9 deprecated, so revisit this pin when the plugin stack supports 10. Do not suppress peer errors to make an upgrade appear compatible.
- FastAPI 0.162.2 resolves Starlette 1.10.0. Its TestClient prefers HTTPX2; `httpx2==2.16.0` avoids the legacy HTTPX fallback warning observed in the first test run. This is a development dependency, not a model-provider client decision.
- Next.js generates `apps/web/AGENTS.md` with a pointer to the installed framework documentation. It is retained for framework-specific maintenance guidance; owner review/commit instructions still apply.

These are dependency compatibility findings, not comparative performance results. Reconsider versions through explicit upgrades and relevant checks. No benchmark numbers or cloud/provider choices are implied.

## 7. Review and commit

The changes are intentionally **unstaged and uncommitted**. Inspect tracked edits with `git diff`; new files need opening individually or reviewing in the editor's Source Control view because ordinary `git diff` does not show their contents.

Suggested commit after review: `feat(foundation): scaffold web and API applications`. Include `S1-02` in its body along with verification results. Before committing, update S1-02 from Awaiting review to Done and align the current-status summaries in README/roadmap/stage; keep that update in the same reviewed commit. Stage explicit paths, inspect `git diff --cached`, then commit. The agent must wait for explicit authorization to stage or commit.

After review and those status edits, the owner can run these commands (they have **not** been executed by the agent):

```powershell
$reviewedPaths = @(
    '.gitattributes', '.gitignore', 'AGENTS.md', 'README.md',
    'apps/backend', 'apps/web',
    'docs/development/local-development.md',
    'docs/delivery/git-workflow.md', 'docs/delivery/roadmap.md',
    'docs/delivery/stages/01-foundation.md', 'docs/delivery/task-template.md',
    'docs/design/foundation.md'
)
git add -- $reviewedPaths
git diff --cached --stat
git diff --cached
# Run only after inspecting the staged changes:
git commit -m "feat(foundation): scaffold web and API applications" -m "S1-02: Add independent Next.js and FastAPI skeletons, locked dependencies, validated settings, liveness, request diagnostics, and setup instructions. Verified frontend lint/types/build, backend Ruff/mypy and 11 tests, locked installs, and live smoke checks."
```

If staging reveals an unintended file, unstage that specific path with `git restore --staged -- <path>`; this preserves its working-tree contents. No push is included above.

After a reviewed commit, the next recommended step is publishing the topic branch and opening a PR, then merging after review. See the [remote publication sequence](../delivery/git-workflow.md#remote-publication-sequence); committing locally alone does not update GitHub.

Keep `.venv`, `node_modules`, `.next`, caches, local `.env` files, and tool downloads out of Git. The next scoped task is S1-03: dedicated PostgreSQL, migrations, and readiness. It has not started.
