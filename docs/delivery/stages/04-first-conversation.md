# Stage 4 — First complete conversation

Previous follow-up (committed as `40d7036`): the owner committed S4-04 as `702ce23` on `feat/conversation-history` and requested continued work on that branch. Added `dev.ps1` for explicit paid-worker startup with locked dependencies, local target/port checks, storage/migrations/checkpoint setup, process logs and owned-process cleanup. Added a responsive conversation/chat/document workspace, opposing message bubbles, persistent composer, older-history scroll preservation and automatic processing/readiness refresh. No backend product API or document scope changed.

Verification for that follow-up: backend lint/format, strict typing and 91 tests passed; frontend lint/types, 29 tests and production build passed. Launcher `-Check` passed without starting application services or calling providers. Focused Windows tests verify occupied-port refusal and owned descendant cleanup without terminating unrelated processes. The initial cleanup test caught a startup race; processes are now created suspended, assigned to a Job Object and resumed before spawning children. Full paid-service startup and manual desktop/mobile UI review are pending; no browser automation or paid calls were run for that follow-up.

Current status: PR #19 merged as `292f4b6`. The owner subsequently reported the manual UI check complete. The Stage 4 polling-based conversation milestone is accepted; SSE remains deferred. Full paid-service launcher startup has not been separately confirmed. Next: propose Stage 5 tasks before implementation.

| Task | Outcome | Status |
| --- | --- | --- |
| S4-01 | Accept private questions with consistent daily allowance and retries | Done — merged in PR #14 |
| S4-02 | Run authorized hybrid retrieval and an initial model through LangGraph | Done — merged through PR #18 |
| S4-02a | Model catalog, Azure/Bedrock adapters and credential configuration | Done — merged in PR #15 |
| S4-02b | Azure embeddings, Chroma and BM25 source indexing | Done — checks passed; owner authorized integration into main |
| S4-02c | Authorized hybrid retrieval with rank fusion | Done — merged in PR #17 |
| S4-02d | Worker/LangGraph execution and saved cited answers | Done — merged in PR #18 |
| S4-03 | Submit questions and display cited answers in the UI | Done — merged; manual UI check owner-reported; SSE deferred |
| S4-04 | Reopen conversations and ask follow-up questions | Done — merged in PR #19; manual UI check owner-reported |
| S4-05 | Verify evidence integrity and execution failure recovery | Done — merged in PR #19; scripted checks passed and manual UI check owner-reported |

S4-01 implements question admission, stored runs and allowance inspection in the backend. The owner selected five accepted questions per day, resetting at midnight India time. `DAILY_QUESTION_LIMIT` changes the limit. A request key belongs to an account and is bound to the submitted question and collection. Replays return the same run even after the allowance is exhausted or a new day begins.

S4-01 recorded `accepted` runs. S4-02d queues new submissions for execution; historical accepted runs stay unscheduled. [ADR-005](../../decisions/0005-question-admission.md) records the transaction and reset policy.

On 18 November 2026 the owner chose hybrid retrieval for S4-02. Subsequent planning selected Azure GPT-5.4 mini/nano (2026-03-17), text-embedding-3-large (1), and AWS Nova Micro/Lite in Sydney, with Chroma/BM25 retrieval to follow. The owner reported cloud verification and approved implementation of S4-02a only. GCP is deferred. Live application-call budget remains undecided.

S4-02a adds a validated JSON catalog, optional secret-safe settings, async Azure Responses/embedding access, Bedrock Converse off the event loop, and normalized identity/usage/timing/completion results. SDK retries and provider fallback are disabled. Embeddings validate dimensions, ordering and finite values. Offline configuration inspection is `python -m sourcethread.ai`; setup is in the shared development guide. The full backend check entry point passed lint, formatting, strict typing and 50 tests (24 new offline provider cases). Provider tests use mocked HTTP/stubbed AWS and block external socket connections. No paid calls, UI checks, database changes or question execution occurred. Cloud verification remains owner-reported; live application integration is pending. Streaming and persisted run execution follow in later subtasks.

The backend check entry point passed, including 26 existing tests. A focused disposable PostgreSQL check passed migration upgrade/downgrade, ownership, duplicate requests, concurrent final-slot admission across collections, midnight reset, old-key replay and rollback after an insert failure. Manual API inspection remains available through the development API docs. Stage 3 UI review remains pending; [PR #13](https://github.com/NaveedWaddo/SourceThread/pull/13) has merged its feature branches into main.

S4-01 previously upgraded the local database to `0009_question_admission`, was committed as `689f279`, and merged through [PR #14](https://github.com/NaveedWaddo/SourceThread/pull/14). S4-02a was committed as `9f1ca6f` and merged through [PR #15](https://github.com/NaveedWaddo/SourceThread/pull/15) on 22 November 2026 at `0ae17e9`, following owner authorization. Local main was fast-forwarded and `feat/hybrid-source-indexing` created for the approved S4-02b implementation.

S4-02b adds migration `0010_hybrid_indexing`, pinned local Chroma, a separate indexing worker, bounded Azure embedding batches, persisted BM25 snapshots, compatible vector reuse, owner-only status, explicit backfill/retry and deletion/orphan cleanup. Source mutations invalidate the index transactionally; only matching, complete generations publish. All 63 backend tests, Ruff checks and strict typing passed. The focused disposable PostgreSQL/real Chroma check passed migration upgrade/downgrade/schema comparison, ownership, lease recovery/fencing, publication, reuse, provider failure/retry, refreshed passages, deletion cleanup and incompatible-profile rejection, using synthetic embeddings only. Test resources were removed. The development schema has not been upgraded; run the shared setup guide's migration command before starting updated applications. Live Azure indexing and manual UI review remain pending; no paid calls, browser checks or benchmarks ran. The owner subsequently authorized committing and integrating S4-02b into main. The branch audit found all other local and remote branch commits already included in main; no historical branch required another merge.

On 24 November 2026, the owner authorized real Azure development calls, deferred a monetary cap while monitoring Azure costs, and requested sequential implementation without commits. S4-02c on `feat/hybrid-retrieval` adds an internal async retrieval service and operator CLI: owned/current compatible snapshot, one query embedding, generation-scoped Chroma search restricted to snapshot passage IDs, BM25, equal-weight RRF, and final PostgreSQL version/ownership/citation checks. Defaults are 20 candidates per search, six complete passages and 8,000 evidence characters; they are initial bounds, not benchmark-selected settings. Existing keyword search and daily question admission are unchanged. No public paid retrieval endpoint is added; S4-02d will call the service from admitted runs.

Verification: all 78 backend tests, Ruff lint/format and strict typing passed. Focused disposable PostgreSQL/Chroma checks passed rank fusion, citation reads, foreign-owner rejection, incompatible profiles and stale-generation rejection, alongside the existing indexing contracts. With owner-approved synthetic data, one real Azure indexing batch and three query embedding requests succeeded: keyword ranked `authentication.txt` first; paraphrase ranked `cache.txt` first; an unrelated question still produced neighbours, confirming that retrieval rankings cannot establish sufficient evidence. Query token counts were 10, 13 and 10; these exclude indexing usage and are not a cost estimate. Test database and vector collections were removed. No generation calls, browser checks or benchmarks ran. The local ignored Azure URL was corrected from the project endpoint to the resource inference endpoint. Changes remain unstaged/uncommitted for review.

S4-02c subsequently merged through PR #17. On 25 November local main was fast-forwarded to `2bfb31f`, then `feat/cited-answers` was created from it. The owner confirmed catalog `gpt-5.4-mini`, polling first (SSE later), and invalidation of answers when their source is deleted/refreshed.

S4-02d and initial S4-03 implement migration `0011_answer_execution`, leased question jobs, a retrieve → generate → finalize LangGraph workflow, PostgreSQL checkpoints, bounded generation, saved cited paragraphs/insufficient-evidence outcomes, usage metadata and source invalidation. The collection page adds submission, allowance/index readiness, status polling, safe same-key replay and expandable citation passages. Latest-run restoration uses account/collection-scoped session storage; history and conversational context remain S4-04. [ADR-006](../../decisions/0006-cited-answer-execution.md) records recovery and source-retention choices.

Verification: backend Ruff/strict typing and 85 tests passed; frontend lint/types, 27 tests and production build passed. Focused disposable database checks cover migration/schema agreement, authorization, idempotency, source refresh/delete, checkpoint privacy, invalid citations, lease fencing and resuming saved generation results without another model call. A bounded real Azure check used one indexing batch, two query embeddings and two `gpt-5.4-mini` generations: the cache-expiration answer cited the supplied passage; an unrelated geography question returned insufficient evidence. These observations are not a benchmark. Development data/schema were not migrated. Manual UI review is pending; no browser checks or CI were added. Changes remain unstaged/uncommitted for owner review.

Next: owner startup/UI review, then S4-04 saved conversation history and explicit follow-up context; SSE remains deferred. Broader evidence/recovery scenarios remain S4-05.

On 26 November the owner authorized development migration and Git publication. The local development database was upgraded from `0010_hybrid_indexing` to `0011_answer_execution`; LangGraph's `graph` tables were initialized. Alembic reports head with no pending schema differences. Account, collection, source and question counts were unchanged. No generation worker or paid calls were started. This increment is being committed and published on `feat/cited-answers` for a draft PR; manual UI review remains pending before merge.

Review/commit scope for this increment (paths are relative to the repository root; review new files as well as `git diff`):

```text
apps/backend/pyproject.toml
apps/backend/uv.lock
apps/backend/migrations/versions/0011_answer_execution.py
apps/backend/scripts/check_answers.py
apps/backend/scripts/check_database.py
apps/backend/src/sourcethread/answers/
apps/backend/src/sourcethread/api/questions.py
apps/backend/src/sourcethread/api/sources.py
apps/backend/src/sourcethread/db/models.py
apps/backend/src/sourcethread/worker.py
apps/backend/tests/test_answers.py
apps/web/src/app/api/v1/questions/route.ts
apps/web/src/app/collections/page.tsx
apps/web/src/app/collections/questions.tsx
apps/web/src/lib/questions.ts
apps/web/tests/questions.test.ts
docs/decisions/0006-cited-answer-execution.md
docs/delivery/stages/04-first-conversation.md
docs/development/local-development.md
```

Suggested commit: `feat(answers): generate cited answers with LangGraph and polling`. After owner review/commit, recommend pushing `feat/cited-answers` and opening a PR to `main`; merge after resolving review/manual UI findings. No publication is authorized by implementation approval alone.

### S4-04 — Saved conversations and follow-ups

On 26 November, PR #18 was observed merged at `55cbb6e`; local main was fast-forwarded and `feat/conversation-history` created. Migration `0012_conversations` preserves existing questions as individual conversations. New first turns create their conversation atomically with admission. Owner-scoped, cursor-paginated history/list APIs and the UI support reopening, new conversations, older turns and polling. Follow-ups retain up to three prior completed run IDs, freshly validate usable answers and pass bounded context to retrieval/generation. One active turn per conversation prevents ambiguous concurrent continuations. Invalidated answers are omitted from context. ADR-006 records bounds and the deterministic-context tradeoff.

Checks: backend Ruff/strict typing and 89 tests; frontend lint/types, 29 tests and production build passed. Disposable DB checks passed legacy backfill, schema agreement, guarded downgrade, ownership, pagination, idempotency, quota/concurrent admission, cross-conversation context exclusion and invalidation. Existing answer recovery/citation checks passed. A synthetic real Azure run made one indexing batch, two query embeddings and two generations: the follow-up “What remains authoritative after they expire?” produced a cited PostgreSQL answer after the cache-expiration turn. This is a smoke check, not a benchmark. Test storage was removed; only the Chroma service started for verification was stopped. The development database remains at `0011`; apply `0012` before running updated code. Manual UI checks remain pending, with no browser automation or CI added.

Changes remain unstaged/uncommitted. Suggested commit: `feat(conversations): persist history and ground follow-up answers`. Review these exact paths; then commit/push `feat/conversation-history` and open a PR to main after owner authorization. Merge after review. Next: S4-05 evidence integrity and recovery scenarios, with SSE still deferred.

```text
apps/backend/migrations/versions/0012_conversations.py
apps/backend/scripts/check_answers.py
apps/backend/scripts/check_conversations.py
apps/backend/scripts/check_database.py
apps/backend/src/sourcethread/answers/context.py
apps/backend/src/sourcethread/answers/jobs.py
apps/backend/src/sourcethread/answers/workflow.py
apps/backend/src/sourcethread/api/questions.py
apps/backend/src/sourcethread/db/models.py
apps/backend/tests/test_conversation_context.py
apps/web/src/app/api/v1/questions/route.ts
apps/web/src/app/collections/questions.tsx
apps/web/src/app/collections/run-answer.tsx
apps/web/src/lib/questions.ts
apps/web/tests/questions.test.ts
docs/decisions/0006-cited-answer-execution.md
docs/delivery/roadmap.md
docs/delivery/stages/04-first-conversation.md
docs/development/local-development.md
```

### S4-05 — Failure messages and focused recovery checks (tasks 1–2)

27 November: added safe, distinct messages for model access/limits, timeouts, unknown generation outcomes, unavailable or changed sources and rejected answer output. Failed answers offer **Use question again** (fills the composer; explicit submission uses a new allowance slot) and **View documents**. Indexing failures explain the operator recovery requirement and offer a readiness refresh. Expired sessions stop polling and hide the workspace with a sign-in link; an uncertain submission retains its original key across sign-in. Existing lease fencing, source invalidation and explicit retry policy are preserved. No schema change.

Checks passed: backend entry point (Ruff, formatting, strict typing, 108 tests); frontend `check:quick` (lint/types, 32 tests), plus targeted lint after the final session-key change; `check_database.py --answers-only` and `--questions-only`. Disposable checks cover concurrent duplicate submissions/quota, expired-session read/write rejection, interruption before generation, unknown outcome without another call, resuming saved results, stale lease writes, model access/rate/timeout failures, invalid citations and source refresh/deletion during generation. Synthetic providers only; temporary databases/vector collections removed. Existing running services were left running. No paid calls, browser automation, CI or development DB migration occurred.

At implementation handoff, manual acceptance was pending. The owner then authorized Git integration (PR #19) and subsequently reported the manual UI check complete. This is owner-reported evidence, not an automated visual check or production release approval.

Commit scope: `fix(answers): clarify failures and verify recovery paths` (body: `S4-05 tasks 1–2`). The PR also includes the existing saved-conversation and development-workspace commits; preserve this meaningful commit series. Reviewed paths for the recovery commit:

```text
apps/backend/src/sourcethread/answers/failures.py
apps/backend/src/sourcethread/answers/__main__.py
apps/backend/src/sourcethread/answers/jobs.py
apps/backend/src/sourcethread/answers/workflow.py
apps/backend/scripts/check_answers.py
apps/backend/scripts/check_database.py
apps/backend/scripts/check_question_admission.py
apps/backend/tests/test_answers.py
apps/web/src/app/collections/questions.tsx
apps/web/src/app/collections/run-answer.tsx
apps/web/src/lib/question-requests.ts
apps/web/tests/question-requests.test.ts
docs/development/local-development.md
docs/delivery/stages/04-first-conversation.md
```
