# S1-04 — Frontend-to-API connection: review plan

Date: 10 November 2026

Status: Approved by the owner on 10 November 2026; implementation and verification evidence belongs in the Stage 1 tracker. Approval does not authorize commits or publication.

References: [Stage 1 tracker](01-foundation.md), [foundation routing contract](../../design/foundation.md), [development guide](../../development/local-development.md), [Git workflow](../git-workflow.md).

## 1. Outcome and dependency

A developer can open a small connection-check page in Next.js, request backend readiness, and see loading, success, dependency failure, API-unreachable, and retry/recovery states. The request travels through the web origin, proving the planned routing boundary.

S1-03 implementation is present in commit `696cea9`; the working tree was clean when planning began. On implementation startup, a fresh remote inspection confirmed [PR #3](https://github.com/NaveedWaddo/SourceThread/pull/3) merged into `main` at `c26f2a9`. The stage tracker was reconciled with that evidence. S1-04 uses a new topic branch, `codex/s1-04-api-connection`, based on that remote main.

The dependency and plan review are resolved; follow the ordered steps below.

## 2. Recommended request path

```text
Developer clicks Check connection
  → React component uses fetch('/api/v1/health/ready')
  → Next.js route handler forwards to server-only API_ORIGIN
  → FastAPI checks database connectivity and migration revision
  → Validated response returns through Next.js to the component
```

This is an internal foundation exercise, not a chat feature or a public release. Keep the starter landing page honest and largely unchanged.

## 3. Meaningful choices

| Decision | Alternatives | Recommendation |
| --- | --- | --- |
| HTTP client | Native fetch; Axios | Native fetch with a small typed helper. No current requirement justifies another client dependency. Explicitly handle HTTP errors, parsing, timeouts, and cancellation. |
| UI state | React state; global store | A local discriminated-union state in React is enough for one check. No Redux/Zustand or shared client store. |
| Server-state management | Manual request; TanStack Query | Keep this one diagnostic request manual. Revisit TanStack Query when collections/sources introduce reusable cached server data. That future recommendation is not a dependency added here. |
| Same-origin forwarding | Next.js rewrite; route handler; direct browser call with CORS | Use a narrow route handler. A rewrite is shorter, but a handler lets us normalize upstream outages and enforce a deadline. Direct browser access adds cross-origin configuration and departs from the accepted routing boundary. |
| Verification | Browser automation; scripts plus owner UI checks | Use scripts for contracts and HTTP behavior; the owner checks rendering and interaction. No agent browser use. |

The route handler is a transport boundary, not a second backend. FastAPI retains database checks and future business/authorization rules. Keep it limited to this health endpoint; do not build a generic catch-all proxy, token system, or streaming framework now. Revisit forwarding design when authentication, uploads, or SSE impose concrete requirements.

The installed Next.js 16.4.5 documentation supports route handlers using Request/Response APIs. Implementation must consult the installed version's route, caching, and environment-variable guidance rather than relying on older framework conventions.

## 4. Ordered implementation steps

### Step 1 — Define the contract and server configuration

- Define TypeScript types and small runtime validators for the existing readiness bodies: ready, database unavailable, schema missing, and revision mismatch. A TypeScript cast alone does not validate network data.
- Add server-only `API_ORIGIN`, defaulting locally to `http://127.0.0.1:8000`. Validate an HTTP(S) origin without embedded credentials, query strings, fragments, or a path prefix. Keep it out of `NEXT_PUBLIC_*` and browser bundles.
- Explain configuration errors clearly on the server without printing raw settings to the browser. Changing server configuration requires restarting the web process.

**Check:** Valid configurations and response variants parse; malformed configuration and response bodies fail safely. Existing local env files are preserved.

### Step 2 — Add the narrow Next.js forwarding route

- Implement `GET /api/v1/health/ready` in the Next.js app; forward only to the fixed FastAPI readiness path using the configured origin.
- Make upstream requests and responses non-cacheable. Do not blindly forward browser cookies, authorization, arbitrary headers, query parameters, or upstream redirects.
- Preserve valid backend readiness HTTP 200/503 bodies and a validated backend `X-Request-ID` when present.
- Return small, safe JSON transport errors for unreachable upstream (502), invalid upstream response (502), and upstream deadline expiry (504). Never pass raw upstream HTML, exception messages, credentials, or internal URLs to the browser.
- Proposed bounds: backend already has a five-second readiness deadline; give the forwarding request seven seconds and the browser request ten seconds. These are initial timeout choices, not measured latency targets. Abort upstream work when the incoming request is cancelled where supported.

**Check:** Test the HTTP status/body matrix, malformed/non-JSON responses, request-ID propagation, cache headers, timeout, cancellation, and fixed destination. The route must not turn FastAPI's valid dependency 503 into a generic success or networking error.

### Step 3 — Build the developer connection view

- Add a small `/dev/connection` page, available in development only, linked from the starter page only in development. This keeps engineering diagnostics out of the eventual product flow.
- Use a Check connection button and local React state: idle → checking → ready / service not ready / request failed.
- Explain outcomes plainly: API reachable and ready; API reachable but database/schema not ready; API could not be reached; request timed out; unexpected response.
- Show a Retry action after failure. Disable duplicate requests while checking and clean up in-flight requests on unmount so late results cannot overwrite a newer state.
- Use readable status text and accessible status announcements; do not communicate success/failure through color alone. An optional request ID helps debugging.

**Check:** No automatic retry loop or background polling. After backend recovery, an explicit retry succeeds without reloading the page. No fake chat, uploads, or account controls are added.

### Step 4 — Add focused script-based checks

- Test response validation and request/cancellation logic independently of rendering. Prefer the pinned Node runtime's built-in test runner for pure helpers if its TypeScript support fits cleanly; otherwise explain a small Vitest setup before adding it. Do not introduce several testing libraries merely for this view.
- Add a repeatable HTTP smoke command that exercises the real Next.js route. Controlled upstream fixtures cover valid 200/503, malformed response, unavailable upstream, and timeout. These fixtures test transport behavior; they are not evidence that FastAPI/database integration works.
- Separately verify the Next.js route against real FastAPI with the S1-03 database available, and recovery after an owned test API process is restarted. Do not stop the owner's unrelated servers or reset the database. Use owned ports/processes and cleanup, and avoid collisions with a running developer Next.js instance.
- Run frontend lint, TypeScript, relevant tests, and production build. The production build should exclude the developer page from normal use; the HTTP forwarding route still needs production-server verification. Reuse the check entry points for later CI; hosted CI remains S1-05.

**Check:** Script failures return a nonzero exit status; unavailable prerequisites are reported rather than silently counted as passes. A passing HTTP script does not establish browser rendering correctness.

### Step 5 — Update documentation and record evidence

- Extend the shared development guide and short frontend README with `API_ORIGIN`, startup, checks, and troubleshooting.
- Record the choice of route handler, the status/error contract, and its limitations in the foundation document.
- Update the stage tracker with actual commands/results and pending owner checks. Leave changes unstaged and uncommitted for review.

## 5. Owner's manual UI checklist

1. Start the project database, migrated backend, and frontend; open `/dev/connection` yourself.
2. Click Check connection and confirm the loading indication and ready result.
3. Stop your backend, check again, and confirm a useful error plus Retry.
4. Restart the backend and retry; confirm recovery without refreshing the page.
5. Check keyboard operation, status readability, and narrow/wide layouts.

Backend database-failure states are already exercised in S1-03; controlled S1-04 tests will verify their transport/UI classification. The owner can optionally inspect a real dependency failure, but routine frontend checks must not interrupt the development database automatically. Manual results remain pending until reported by the owner.

## 6. Expected change areas and boundaries

- `apps/web/src/app/api/v1/health/ready/route.ts`: fixed forwarding endpoint.
- Small server configuration, response-contract, and fetch helper modules under `apps/web/src/lib/`.
- `apps/web/src/app/dev/connection/` and a development-only navigation link.
- Focused tests/check script, web package scripts, `.env.example`, and README.
- Shared setup/foundation documentation and the Stage 1 record.

No backend business logic, schema changes, authentication, cache library, model provider, streaming implementation, cloud provisioning, or performance benchmark is included. A successful JSON health request does not prove future SSE, uploads, or cancellation through production ingress.

## 7. Review and Git handoff

The initial planning turn changed only this plan and its tracker link. The owner subsequently approved implementation; include the approved plan with the focused S1-04 implementation commit after review. Ordinary implementation approval does not authorize staging, committing, pushing, creating a PR, or merging.

S1-03 integration and branch setup are complete. After implementation review and an authorized commit, push the S1-04 branch and open its own PR to `main`; merge after review. Hosted CI remains S1-05 work.
