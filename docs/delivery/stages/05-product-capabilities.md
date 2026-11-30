# Stage 5 — Broader product capabilities

| Task | Outcome | Status |
| --- | --- | --- |
| S5-01 | SSE progress and validated answer delivery, reconnect and access checks | Review — implemented; manual checks pending |
| S5-02 | Durable Stop response, worker interruption and late-result fencing | Review — implemented; manual checks pending |
| S5-03 | Select an eligible configured model | Proposed next task |
| S5-04 | Bounded investigation, with web access only when requested | Proposed |
| S5-05 | Saved cited reports | Proposed |

Controlled memory, routing/fallback and caching remain in scope for later task planning. Token-by-token unvalidated output is deferred. Benchmarks remain Stage 6 and CI/CD Stage 7.

## S5-01/02 implementation

27 November: owner authorized both tasks. Added authenticated SSE snapshots with fresh session/ownership checks, heartbeat comments, bounded connections/retries and snapshot-based reconnect. Browser answer polling is replaced; source readiness refresh remains. No raw model output is delivered. Stop atomically cancels active runs, preserves quota/history, clears leases/results and interrupts the local worker wait. Late publication is fenced; source invalidation preserves cancelled state. Provider-side cancellation/refunds are not guaranteed. Migration `0013_question_cancellation` is required; the development database has not been migrated by this task. See ADR-006 for tradeoffs.

Verification: backend lint/formatting, strict typing and 112 tests; frontend lint/types and 37 tests passed. Disposable database checks passed SSE ownership/reconnect/quota, queued/in-flight/pre-publication cancellation, terminal completion winning over Stop, idempotent cancellation/replay, expired-session rejection, source changes and existing recovery scenarios. Migration upgrade/empty downgrade and refusal to downgrade with cancelled history also passed. Synthetic providers only. No browser checks or paid calls. Final review continued on 30 November. Manual acceptance for the new controls remains pending in the setup guide; prior Stage 4 acceptance remains recorded separately.

The owner authorized committing/pushing `feat/live-answer-updates` and opening a PR, explicitly without merging. Commit: `feat(chat): stream answer progress and support cancellation`. Manual acceptance remains pending. Reviewed paths:

```text
apps/backend/migrations/versions/0013_question_cancellation.py
apps/backend/scripts/check_answers.py
apps/backend/scripts/check_database.py
apps/backend/scripts/check_question_admission.py
apps/backend/src/sourcethread/answers/__main__.py
apps/backend/src/sourcethread/answers/evidence.py
apps/backend/src/sourcethread/answers/jobs.py
apps/backend/src/sourcethread/answers/workflow.py
apps/backend/src/sourcethread/api/live_questions.py
apps/backend/src/sourcethread/api/questions.py
apps/backend/src/sourcethread/application.py
apps/backend/src/sourcethread/db/models.py
apps/backend/tests/test_question_stream.py
apps/web/src/app/api/v1/questions/route.ts
apps/web/src/app/collections/questions.tsx
apps/web/src/app/collections/run-answer.tsx
apps/web/src/lib/question-stream.ts
apps/web/src/lib/questions.ts
apps/web/tests/question-stream.test.ts
docs/decisions/0006-cited-answer-execution.md
docs/development/local-development.md
docs/delivery/roadmap.md
docs/delivery/stages/04-first-conversation.md
docs/delivery/stages/05-product-capabilities.md
```
