# Stage 2 — Accounts and private collections

Stage status: In progress. The first user journey is to sign up, sign in, and create a named private collection.

| Task | Deliverable | Completion check | Status |
| --- | --- | --- | --- |
| S2-01 | Local username/password signup, sign-in, sign-out, and recovery with a stable PostgreSQL account ID. | A signed-in user can retrieve their own account, a returning user gets the same internal ID, and a request without valid credentials receives 401. | Awaiting review |
| S2-02 | FastAPI endpoints to create, list, open, and rename collections. Derive the owner from the authenticated user on every request. | With two test accounts, each sees only their own list. Using the other account’s collection ID to read or rename returns 404 and leaves its data intact. | Awaiting review |
| S2-03 | A private collections page with an empty state, create and rename actions, and a sign-in prompt when the session expires. | A user can sign in, create and rename a collection, then sign out. Switching accounts clears the previous account’s displayed data. | Awaiting review |

FastAPI owns credentials, opaque sessions and collection authorization. PostgreSQL stores Argon2id password hashes and digests of random session and recovery tokens. Next.js uses an HTTP-only, same-site cookie and same-origin form actions. Production cookies require HTTPS. No hosted identity configuration is required.

Frontend TypeScript and changed-file lint passed. Backend Ruff and mypy passed. A disposable PostgreSQL check exercised registration, login, recovery-code rotation, stable account identity, and session revocation on reset and logout. The local development database is at `0003_local_sessions`. The two-account browser walkthrough is pending owner review. [Local setup and walkthrough](../../development/local-development.md#sign-in-to-private-collections).
