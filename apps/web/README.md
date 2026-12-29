# SourceThread frontend

Next.js App Router with TypeScript and Tailwind. The home page links to private collections and a development-only API connection check. For accounts, follow [the local sign-in instructions](../../docs/development/local-development.md#sign-in-to-private-collections).

Start with the [shared setup guide](../../docs/development/local-development.md) for tool versions, installation, environment files, and troubleshooting. It is the source of truth for onboarding. Commands below run from the **repository root**; inside `apps/web`, omit `--dir apps/web`.

```sh
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web dev
```

On Windows, use `.\dev.ps1 -Service frontend` from the repository root to select pinned tools and run these steps automatically. See the shared guide for full-app startup.

Open `http://localhost:3000`; stop with Ctrl+C. The starter page runs independently. To use `/dev/connection`, start the migrated database and API using the shared guide. Server-only `API_ORIGIN` defaults to `http://127.0.0.1:8000`; use `.env.example` as a reference if changing it, then restart Next.js. The browser calls a relative URL on its own origin.

## Verification

```sh
# During edits: ESLint, TypeScript, and focused fetch/contract tests
pnpm --dir apps/web check:quick

# Before review / future CI: the above plus a production build
pnpm --dir apps/web check

# Real Next production route with controlled upstream fixtures; no database needed
pnpm --dir apps/web check:http

# Also verifies real FastAPI/database readiness and owned API stop/restart recovery
pnpm --dir apps/web check:http --real-api
```

Commands return a nonzero status on failure. They do not auto-fix source files, but Next/TypeScript generate type files and build caches. Individual `lint`, `typecheck`, `test`, and `build` scripts remain available. Run one check/build command at a time. The HTTP script builds into `.next-http-check`, uses temporary loopback ports, stops only its own processes, and restores framework-generated type references. Real API mode needs the backend environment installed/configured and the database already migrated; it does not start, stop, or reset the database.

ESLint checks code rules; TypeScript checks type compatibility; the build checks production compilation. Node's built-in runner tests response validation, failures, deadlines, cancellation, and retry helpers. HTTP checks exercise the real route and production page gate. They do not prove visual layout or component interactions. The owner performs the [manual checklist](../../docs/development/local-development.md#manual-checks-for-the-owner). Browser automation is used only when explicitly requested. No dedicated frontend formatter is configured yet.

## Where to work

- `src/app/page.tsx`: page content.
- `src/app/layout.tsx`: document metadata and shared layout.
- `src/app/globals.css`: styling.
- `src/app/dev/connection/`: development-only view with local React state.
- `src/app/api/v1/health/ready/route.ts`: fixed same-origin forwarding route.
- `src/lib/health/`: response validation, server forwarding, and browser fetch helper.
- `tests/health.test.ts`, `scripts/check-http.mjs`: focused logic and HTTP checks.
- `package.json` and `pnpm-lock.yaml`: dependency declarations and resolution.

Do not put secrets in `NEXT_PUBLIC_*` variables. See the [Git workflow](../../docs/delivery/git-workflow.md) before committing or publishing changes.
