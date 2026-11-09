# SourceThread frontend

Next.js App Router with TypeScript and Tailwind. This task supplies a static starter page; accounts, uploads, conversations, and API integration are not implemented yet.

Start with the [shared setup guide](../../docs/development/local-development.md) for tool versions, installation, environment files, and troubleshooting. It is the source of truth for onboarding. Commands below run from the **repository root**; inside `apps/web`, omit `--dir apps/web`.

```sh
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web dev
```

Open `http://localhost:3000`; stop with Ctrl+C. No environment variables or running backend are required for the current starter page.

## Verification

```sh
# During edits: ESLint and TypeScript, including generated Next route types
pnpm --dir apps/web check:quick

# Before review / future CI: the above plus a production build
pnpm --dir apps/web check
```

Both stop on the first failure. These commands do not auto-fix source files, but Next/TypeScript generate their usual type files and build caches. Individual `lint`, `typecheck`, and `build` scripts remain available for diagnosing failures. Run one check command at a time in this application directory.

ESLint checks code rules; TypeScript checks type compatibility; the build checks production compilation. They do not prove visual layout or user interactions. The owner performs the [manual checklist](../../docs/development/local-development.md#manual-checks-for-the-owner). Browser automation is used only when explicitly requested. There are no frontend behavior tests for this static page; add meaningful tests when interactive behavior arrives. No dedicated frontend formatter is configured yet.

## Where to work

- `src/app/page.tsx`: page content.
- `src/app/layout.tsx`: document metadata and shared layout.
- `src/app/globals.css`: styling.
- `package.json` and `pnpm-lock.yaml`: dependency declarations and resolution.

Do not put secrets in `NEXT_PUBLIC_*` variables. See the [Git workflow](../../docs/delivery/git-workflow.md) before committing or publishing changes.
