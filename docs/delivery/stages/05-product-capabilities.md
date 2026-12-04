# Stage 5 — Broader product capabilities

| Task | Outcome | Status |
| --- | --- | --- |
| S5-01 | SSE progress and validated answer delivery, reconnect and access checks | Review — implemented; manual checks pending |
| S5-02 | Durable Stop response, worker interruption and late-result fencing | Review — implemented; manual checks pending |
| S5-03 | Select an eligible configured model | Review — implemented and script-verified; manual UI check pending |
| S5-04 | Bounded investigation, with web access only when requested | Proposed |
| S5-05 | Saved cited reports | Proposed |

Controlled memory, routing/fallback and caching remain in scope for later task planning. Token-by-token unvalidated output is deferred. Benchmarks remain Stage 6 and CI/CD Stage 7.

## S5-01/02 implementation

27 November: owner authorized both tasks. Added authenticated SSE snapshots with fresh session/ownership checks, heartbeat comments, bounded connections/retries and snapshot-based reconnect. Browser answer polling is replaced; source readiness refresh remains. No raw model output is delivered. Stop atomically cancels active runs, preserves quota/history, clears leases/results and interrupts the local worker wait. Late publication is fenced; source invalidation preserves cancelled state. Provider-side cancellation/refunds are not guaranteed. Migration `0013_question_cancellation` is required; the development database has not been migrated by this task. See ADR-006 for tradeoffs.

Verification: backend lint/formatting, strict typing and 112 tests; frontend lint/types and 37 tests passed. Disposable database checks passed SSE ownership/reconnect/quota, queued/in-flight/pre-publication cancellation, terminal completion winning over Stop, idempotent cancellation/replay, expired-session rejection, source changes and existing recovery scenarios. Migration upgrade/empty downgrade and refusal to downgrade with cancelled history also passed. Synthetic providers only. No browser checks or paid calls. Final review continued on 30 November. Manual acceptance for the new controls remains pending in the setup guide; prior Stage 4 acceptance remains recorded separately.

S5-01/02 committed as `b62c75e` and pushed to `feat/live-answer-updates`. [PR #20](https://github.com/NaveedWaddo/SourceThread/pull/20) was observed open and no longer draft on 3 December; it remains unmerged by explicit owner instruction. Manual acceptance remains pending. Reviewed paths:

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

## Development startup follow-up — Done

3 December: added `dev.ps1 -Service frontend` and `-Service backend` alongside the existing full-app launcher. Each selects pinned tools and installs only its own locked dependencies; component modes leave storage, migrations and workers separate. Updated the shared setup guide and README entry points. Checks passed: backend lint/formatting/strict typing and 119 tests, including mocked launcher dispatch and terminal-environment restoration; both real component `-Check` commands passed. No application services, browser or model calls were started. Manual startup and Ctrl+C checks remain pending with the owner. 4 December: owner authorized committing and publishing `feat/dev-startup-modes` with a PR, without merging. PRs #20 and #21 were observed already merged on GitHub; #21 merged into `feat/live-answer-updates`, not main. Target the startup PR at that branch to isolate this change. Manual startup verification remains pending.

## S5-03 — Manual model selection

30 November: added an authenticated generation-model menu, composer selection and per-question model/provider identity. Eligibility requires both an enabled catalog entry and enabled provider configuration; no remote health checks or silent fallback. New omitted selections use the catalog default; retries return the originally pinned model even after configuration changes. A different explicit model with the same request key is rejected. The worker uses existing Azure/Bedrock adapters, honors the selected output limit and rejects mismatched response identity. No additional migration; PR #20's 0013 remains required.

Checks passed: backend lint/formatting/strict typing and 113 tests; frontend lint/types and 39 tests; disposable database admission, conversation and answer checks. Coverage includes safe model metadata, disabled/embedding/unknown rejection without quota charge, replay after default/settings changes, generation with synthetic results for all four catalog models and mismatched identity rejection. Docker was initially stopped and was started for local checks; the test databases were removed and the project DB/Chroma containers stopped afterward. No cloud calls or browser automation. Manual checks pending: choose Azure/AWS models, confirm saved labels and retry selection, and confirm unavailable/empty choices are understandable.

On 3 December, the owner authorized committing/pushing `feat/model-selection` and opening its dependent PR against unmerged `feat/live-answer-updates`. Commit scope: `feat(models): select and pin the answer model per question`. Retarget the dependent PR to main after PR #20 merges. Do not merge either PR without further authorization. Reviewed paths:

```text
apps/backend/src/sourcethread/api/models.py
apps/backend/src/sourcethread/api/questions.py
apps/backend/src/sourcethread/application.py
apps/backend/src/sourcethread/answers/workflow.py
apps/backend/scripts/check_answers.py
apps/backend/scripts/check_database.py
apps/backend/scripts/check_question_admission.py
apps/backend/tests/test_model_selection.py
apps/web/src/app/api/v1/questions/route.ts
apps/web/src/app/collections/questions.tsx
apps/web/src/app/collections/run-answer.tsx
apps/web/src/lib/questions.ts
apps/web/tests/questions.test.ts
docs/decisions/0006-cited-answer-execution.md
docs/development/local-development.md
docs/delivery/roadmap.md
docs/delivery/stages/05-product-capabilities.md
```
