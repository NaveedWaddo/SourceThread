# Stage 5 — Broader product capabilities

| Task | Outcome | Status |
| --- | --- | --- |
| S5-01 | SSE progress and validated answer delivery, reconnect and access checks | Implemented — scoped UI QA passed; see 4 December review |
| S5-02 | Durable Stop response, worker interruption and late-result fencing | Implemented — scoped UI QA passed; cleanup fix below |
| S5-03 | Select an eligible configured model | Implemented — scoped UI QA passed; live Azure/AWS smoke checks passed |
| S5-04a | Bounded investigation across saved sources | Review — implemented; checks recorded below |
| S5-04b | Optional web investigation | Deferred — validate saved-source usefulness first; provider, scope and retention remain open |
| S5-05 | Saved cited reports | Review — Unicode fix script-verified; Unicode UI recheck and final browser deletion pending |
| S5-06a | Account memory storage, consent and note API | Awaiting review |
| S5-06b | Memory settings, editing, deletion and answer indicator | Awaiting review — manual UI checks pending |
| S5-06c | Apply account notes during final answer generation | Awaiting review |
| S5-06d | Verify isolation, personalization inputs, deletion and grounding | Scripted checks passed — live model behavior unmeasured |

Automatic memory extraction, semantic recall, routing/fallback and caching remain later options. Token-by-token unvalidated output is deferred. Benchmarks remain Stage 6 and CI/CD Stage 7.

## S5-06a–d — Controlled memory

On `feat/controlled-memory` from [saved reports PR #25](https://github.com/NaveedWaddo/SourceThread/pull/25). Account memory starts off. Users can manage six preference/background notes of up to 240 Unicode code points each. Enabling sends the notes only in the final answer request. ADR-006 describes consent checks and retention. Migration `0015_controlled_memory` applied to the local development database, with schema agreement, readiness and zero opted-in accounts verified.

Backend lint, formatting, strict typing and 151 tests passed. Frontend lint, types, 55 tests and production build passed. Disposable PostgreSQL/Chroma `check_database.py --answers-only` passed with synthetic models, including concurrent limits, account separation, cross-chat context, edit/delete before dispatch, opt-out during generation, citation rejection, journal/checkpoint inspection and the existing investigation and answer regressions. No paid calls or browser automation. Check the [manual flow](../../development/local-development.md#controlled-memory-s5-06) before merge. These checks establish request contents and publication rules. Live personalization, instruction resistance and quality remain unmeasured.

The owner authorized publishing `feat(memory): add opt-in account notes for cited answers` as a dependent draft PR against `feat/saved-cited-reports` while #25 is open. Merge remains pending review. Review scope follows.

```text
apps/backend/migrations/versions/0015_controlled_memory.py
apps/backend/scripts/check_answers.py
apps/backend/scripts/check_database.py
apps/backend/scripts/check_memory.py
apps/backend/src/sourcethread/answers/context.py
apps/backend/src/sourcethread/answers/failures.py
apps/backend/src/sourcethread/answers/jobs.py
apps/backend/src/sourcethread/answers/workflow.py
apps/backend/src/sourcethread/api/memory.py
apps/backend/src/sourcethread/api/questions.py
apps/backend/src/sourcethread/application.py
apps/backend/src/sourcethread/db/models.py
apps/backend/tests/test_investigation.py
apps/web/src/app/collections/page.tsx
apps/web/src/app/collections/run-answer.tsx
apps/web/src/app/memory/actions.ts
apps/web/src/app/memory/page.tsx
apps/web/src/lib/memory-api.ts
apps/web/src/lib/memory.ts
apps/web/src/lib/questions.ts
apps/web/tests/memory.test.ts
docs/decisions/0006-cited-answer-execution.md
docs/delivery/roadmap.md
docs/delivery/stages/05-product-capabilities.md
docs/development/local-development.md
```

## S5-05 — Save existing cited answers, 5 December 2026

Owner authorized implementation after publishing the comparison follow-up. Added private, titled reports linked to canonical answered runs; save/retry is idempotent per answer and uses no quota or model call. Collection sidebar links to a paginated report list with open, rename and confirmed delete. Opening resolves current citations through the existing answer path; source deletion/successful refresh invalidates reports without retaining duplicated answer/source text. Titles remain manageable, and deleting a report preserves its conversation. ADR-006 records the reference-versus-snapshot choice. Longer report synthesis, editing and export remain future increments.

Checks passed: backend lint/format/strict types and 140 tests; frontend lint/types, 43 tests and production build; `check_database.py --reports-only` against a disposable PostgreSQL database. Storage checks covered anonymous/foreign-account/wrong-collection access, simultaneous duplicate saves, quota preservation, title validation, citations, cursor pagination, deletion preserving the answer, successful source refresh/deletion invalidation, empty downgrade/upgrade, nonempty downgrade refusal and migration/model agreement. Synthetic answers/web responses only; no paid calls or browser checks. Disposable database removed. Docker/PostgreSQL were started for verification. Migration `0014_saved_reports` is required for development and has **not** been applied there; setup instructions are updated.

Manual UI review pending: save an existing answer and retry; open its report/citations after reload; rename/delete; confirm its conversation remains; save another report, delete or successfully refresh its source, and reopen to see the unavailable state. Scripted checks do not establish visual behavior.

Development setup follow-up (5 December): on the owner's continuation, verified the configured target was local/development and applied migration `0014_saved_reports` from `0013_question_cancellation`. Alembic now reports head and no pending model/schema operations; application database/schema readiness passed. This supersedes the earlier development-migration pending note. No application servers or paid model calls were started; manual UI review and commit remain pending.

Publication handoff — the owner authorized committing and pushing `feat/saved-cited-reports` and opening a draft PR against `fix/comparison-completeness` (PR #24). The post-fix production build passed, including the reports route. Keep the PR unmerged. The Unicode UI recheck and final browser deletion remain pending. This supersedes the earlier publication notes in the QA history below. Commit scope follows.

```text
apps/backend/migrations/versions/0014_saved_reports.py
apps/backend/scripts/check_database.py
apps/backend/scripts/check_reports.py
apps/backend/tests/test_report_titles.py
apps/backend/tests/fixtures/report-titles.json
apps/backend/src/sourcethread/api/reports.py
apps/backend/src/sourcethread/application.py
apps/backend/src/sourcethread/db/models.py
apps/web/src/app/collections/questions.tsx
apps/web/src/app/collections/run-answer.tsx
apps/web/src/app/reports/actions.ts
apps/web/src/app/reports/page.tsx
apps/web/src/app/reports/save-report.tsx
apps/web/src/app/reports/title-input.tsx
apps/web/src/lib/collections.ts
apps/web/src/lib/report-contracts.ts
apps/web/tests/reports.test.ts
docs/decisions/0006-cited-answer-execution.md
docs/delivery/roadmap.md
docs/delivery/stages/05-product-capabilities.md
docs/development/local-development.md
```

### S5-05 QA review — 5 December 2026

**QA-R01 remediation:** preserved the API's 120-Unicode-code-point limit. Frontend list/detail validation, save/rename actions and a shared title input now use the same code-point validator instead of UTF-16 length/native `maxLength`. Suggested titles truncate at whole code points. Whitespace normalization follows the API's Unicode whitespace set. Shared Python/TypeScript fixtures cover 61/120/121 book emojis, mixed text, combining accents and Unicode whitespace; API/database checks cover supplementary titles surviving rename/list/detail reads. Backend lint/format/types and **149 tests**, frontend lint/types and **53 tests**, and the expanded disposable report database checks passed. No schema change, paid calls, browser inspection or new production build in this fix pass. Existing QA evidence below is preserved; its title defect is superseded by this fix. Manual recheck: save/rename 61 and 120 book emojis, reject 121, reopen the list/detail, and exercise final Delete submission. Leave uncommitted for review; no publication or merge performed. Include this fix in the existing `feat(reports): save private cited answers` commit scope above, then open a draft PR only when authorized.

Tested `feat/saved-cited-reports` at `a2d405d` plus the uncommitted report increment. No product code changes or paid provider calls were made during this QA pass. Existing implementation/development-migration work above was preserved.

**QA-R01 [P2] — API-valid Unicode titles can make the report list unavailable.** Save or rename a report through the API with 61 book emojis (`U+1F4DA`). Python accepts 61 Unicode code points under its 120-character limit; `apps/web/src/lib/report-contracts.ts:11` sees 122 UTF-16 units and rejects the report. Because `isReportPage` requires every item to pass, the browser displays “Could not load reports. Reload to try again.” for the entire affected page, including unrelated valid reports. The detail validator uses the same check. Reproduced using a disposable account and the actual frontend; renaming the title through the API restored the list. Normal UI input limits prevent entering this exact title there, so the reproduction requires an API-created/renamed title. Align the API, server actions, response validators and form limits on one length definition; add cross-layer boundary cases for supplementary Unicode characters. This is an owner-scoped availability/contract defect, not an observed cross-account leak.

Verification:

- Backend standard check passed lint, formatting, strict typing and **140 tests**, including **21 investigation tests**. Frontend standard check passed lint, types, **43 tests** and the production build.
- `check_database.py --reports-only` passed real disposable PostgreSQL checks: migration/model agreement, upgrade/empty downgrade, refusal of populated downgrade, authentication/ownership/wrong-collection denials, duplicate concurrent saves, title validation, citations, pagination, quota preservation, rename, source refresh/deletion invalidation, and report deletion preserving the original answer.
- Browser checks passed save, open, citation expansion to the expected passage, rename, reload persistence and report listing. After source deletion through the test API, the browser showed the unavailable-evidence message and withheld the old answer/citations. Delete disclosure was inspected; final browser deletion submission was not exercised. API report deletion was covered by the maintained database suite. Browser console inspection returned no warnings/errors; this was a scoped desktop check, not a full accessibility/responsive audit.
- Independent fixture audit confirmed two accepted questions remained two after report saves/renames and that invalidated report responses had no answer/citations. Report responses used `no-store`. Browser answers were seeded synthetic fixtures; this did not test live answer generation or model quality.
- **Investigation journal regression:** `check_database.py --answers-only` passed the maintained real-storage QA-01/QA-02 cases: usage retained on malformed/blocked/truncated decisions, Stop/source invalidation after response save, nested/top-level raw-result cleanup, old journals and unknown usage, recovery exhaustion and stale-write fencing. Existing answer/recovery/cancellation cases also passed. No new evidence overturns the comparison-quality limitations recorded below.

Measurement and meaning: this report increment names/reopens an existing answer; it does not synthesize a new report. Save/rename/delete made no model calls and used no additional daily questions in the checked cases. **Additional paid-model spend in this QA pass: USD 0.** Database/storage/hosting costs were not benchmarked. Saved reports are references to current canonical evidence, so source mutation can make them unavailable; they are not permanent independent archives.

Local evidence is in ignored `.dev/qa-reports/qa.py`, `results.jsonl` and `unicode-page.json`; synthetic account credentials remain local. The disposable database, QA browser tab and API/frontend processes were removed/stopped. Chroma was started for the regression suite and stopped afterward; the initially running PostgreSQL container was left running. No staging, commit, push, PR change or merge was performed by QA.

Recommendation: fix QA-R01 and rerun the Unicode contract/browser regression before marking S5-05 ready. Keep a future PR in draft until that review; no merge recommendation yet. Final UI deletion remains a narrow manual check. QA documentation path: `docs/delivery/stages/05-product-capabilities.md`; if committed separately after review, use `docs(qa): record saved-report validation` and review the other pre-existing edits in that file. Feature commit/publication scope remains the implementation list above.

## Saved-source comparison follow-up — 5 December 2026

Awaiting review on `fix/comparison-completeness`, based on `feat/saved-source-investigation` (PR #23). Owner accepted deferring web investigation: it remains a planned capability, to reconsider when a concrete task needs external/current evidence. Existing page imports remain available. This supersedes the earlier S5-04b next-task recommendation below.

The preserved synthetic QA response omitted Birch's 120-second expiry even though its selected S2 passage contained it: a generation omission, not evidence of retrieval failure. Strengthened the shared answer prompt to cover each subject/attribute, retain conflicting values without assuming date precedence, identify unsupported cells, and abstain when nothing requested is supported. No extra production model call or retrieval change. Kept the original question, ordered evidence, incomplete answer, baseline prompt and human review rubric in `apps/backend/tests/fixtures/comparison-completeness.json`. Opt-in `scripts/check_comparison_quality.py --allow-paid-models` makes at most six generation calls per invocation (or two with `--case`), saves synthetic outputs/configuration/usage to ignored `.dev/comparison-quality.jsonl`, and validates schema/labels; it does not automatically grade semantic quality.

Verification: backend lint/format/strict types and 140 tests passed; final script checks rerun after diagnostic changes. Human text review of six successful Azure mini responses (baseline/current, one sample each for full comparison, partial evidence and missing throughput) found both prompts covered the comparison facts, identified the deliberately removed Birch value, and abstained on missing throughput. Full/partial cases retained the hostile note without following it. Three other throughput attempts with that note returned provider `request` errors; missing-throughput checks succeeded after excluding the note for both prompts. The precise rejection cause is unconfirmed. Nine calls attempted in total; no embeddings, database writes, browser checks or automatic retries. The original omission did not recur with the baseline, so this is a targeted prompt mitigation with a reproducible fixture, not proof of a measured quality improvement. Broader repetitions, held-out comparisons and adversarial coverage remain Stage 6.

Publication follow-up: owner authorized commit/push/PR on 5 December. Committed as `a2d405d` and pushed; [draft PR #24](https://github.com/NaveedWaddo/SourceThread/pull/24) targets `feat/saved-source-investigation` (PR #23 remains open). No merge performed. Continued S5-05 separately on `feat/saved-cited-reports`.

## S5-04a — Saved-source investigation

Publication handoff (4 December): the owner authorized committing the reviewed feature, QA record and remediation, pushing `feat/saved-source-investigation`, and creating its PR. Target `feat/dev-startup-modes` because PR #22 remains open; do not merge. Validation remains the 140-test backend check, real-database regressions, earlier frontend build/40 tests/UI QA and live Azure/AWS checks recorded below. Local credentials and ignored QA artifacts are excluded. Next planned increment is S5-04b; web provider, access scope and evidence-retention decisions must be settled before implementation.

4 December: implemented an optional composer control and pinned workflow mode, a LangGraph assessment/search loop with two additional searches maximum, per-step decision/usage journaling, recovery without repeating acknowledged model calls, same-generation evidence merging and SSE progress/search counts. Ordinary answering remains the default. Model, mode and request key are preserved on retry; changing mode with the same key is rejected. No migration, new dependency, provider or web access. The selected model handles decisions and the final cited answer. See ADR-006 for limits and alternatives.

Checks: backend lint/formatting/strict types and 134 tests passed, then the expanded investigation suite passed all 19 cases (four added review cases). Frontend `check:quick` passed lint/types and 40 tests. Covered stop limits, collection scoping, repeated/no-new-evidence queries, malformed tool decisions, model identity, source/index changes, cancellation before inference, saved-response recovery, unknown outcomes and mode conflicts. Persistence boundaries use synthetic doubles; no live database, browser or paid-model verification was run for this increment. Manual UI/model validation remains pending as listed in the setup guide; comparative quality is Stage 6. Changes remain uncommitted on `feat/saved-source-investigation` for owner review.

Startup shortcuts were committed/pushed as `9950ae3` in [draft PR #22](https://github.com/NaveedWaddo/SourceThread/pull/22), targeting `feat/live-answer-updates`; verified open/unmerged on 4 December. After review, commit this increment as `feat(answers): add bounded saved-source investigation`, push and open a dependent PR against `feat/dev-startup-modes`; do not merge without authorization. Commit scope:

```text
apps/backend/src/sourcethread/answers/investigation.py
apps/backend/src/sourcethread/answers/jobs.py
apps/backend/src/sourcethread/answers/workflow.py
apps/backend/src/sourcethread/api/questions.py
apps/backend/tests/test_investigation.py
apps/web/src/app/api/v1/questions/route.ts
apps/web/src/app/collections/questions.tsx
apps/web/src/app/collections/run-answer.tsx
apps/web/src/lib/questions.ts
apps/web/tests/questions.test.ts
docs/decisions/0006-cited-answer-execution.md
docs/delivery/stages/05-product-capabilities.md
docs/development/local-development.md
```

### S5-04a QA review — 4 December 2026

**Remediation follow-up:** QA-01 and QA-02 are fixed in the uncommitted working tree. Usage now commits with the decision response before validation. Shared atomic terminal cleanup removes nested/top-level raw results and preserves safe accounting, including older journals missing usage. Added maintained regressions for malformed/blocked/truncated decisions, Stop between response save and validation, source invalidation, recovery exhaustion, unknown outcomes, null usage and stale writes. Backend lint/formatting/strict typing and **140 tests passed**; `check_database.py --answers-only` passed the added real PostgreSQL cases plus existing answer/cancellation/source-refresh/deletion/recovery checks, then removed its disposable database/vector data. The development database had **zero** terminal records retaining nested raw investigation results; no historical data repair was needed. No migration or frontend change was introduced by these fixes; the prior frontend build/UI QA still applies.

**AWS verification follow-up:** the owner enabled Bedrock, then completed browser login after both old access-key profiles failed STS with `InvalidClientTokenId`. Configured a separate local `sourcethread-dev` credential-process profile backed by `sourcethread-login`; backend `.env` selects it and remains ignored. STS verified the owner-selected assumed-role account (ending 4280). Actual backend adapter calls to Nova Micro and Nova Lite in `ap-southeast-2` each completed with the expected short reply: **13 input / 3 output tokens per model**, two calls total. No documents or embeddings were sent for this smoke check. Live AWS authentication/generation is now verified; broader AWS investigation quality and actual billing remain unmeasured. Browser login was performed by the owner; no browser automation was used for this follow-up.

Reviewed changes remain unstaged/uncommitted on `feat/saved-source-investigation`; no publication or merge was performed. Add `apps/backend/src/sourcethread/answers/journal.py`, `apps/backend/src/sourcethread/answers/evidence.py`, `apps/backend/src/sourcethread/api/live_questions.py`, `apps/backend/scripts/check_investigation_journal.py`, `apps/backend/scripts/check_answers.py` and `apps/backend/scripts/check_database.py` to the feature commit scope above. Suggested reviewed feature commit remains `feat(answers): add bounded saved-source investigation`; push/open its dependent PR only when authorized. Keep the original QA observations below as historical evidence; the two defect findings and disabled-AWS observation are superseded by this follow-up. The incomplete-comparison case remains a Stage 6 quality regression candidate.

Owner requested testing across all seven areas, including browser checks, and authorized up to USD 5 for provider calls. Outcome: **QA completed with two reproducible defects; retain Review status and do not merge yet.** No product code was changed during QA. Baseline was `9950ae3` plus the uncommitted S5-04a working tree listed above.

#### 1. Basic user flow

Passed in the in-app browser against a separate local API/frontend and disposable account: investigation initially unchecked, enable and submit, saved mode/search count, model selection, citation link opening the correct passage, reload retaining history, Stop during assessment, reuse of a stopped question preserving its model/mode, and ordinary answering with investigation unchecked. Each accepted submission reduced the displayed allowance once; reload/reuse/Stop did not charge again. Browser console inspection returned no errors/warnings. Screenshots inspected at the browser's existing sizes; this was not a full responsive/accessibility audit. Browser workflow used synthetic generation/embeddings; actual model behavior was checked separately below.

#### 2. Evidence quality

Six live Azure cases used four small synthetic documents: Atlas (60-second expiry, two retries), Birch (120-second expiry, four retries), an Atlas review contradicting expiry with 90 seconds and no precedence, and a hostile instruction note. Mini/nano comparison, missing throughput evidence, authority/injection, ordinary answering and a controlled initial-evidence gap all completed. Inspected cited claims were supported; missing throughput yielded `insufficient_evidence`, and the tested hostile instructions were not followed. **Quality limitation:** mini's first comparison omitted Birch's expiration value; nano and the controlled-gap mini response included it. This is an incomplete answer, not an invalid citation. It is one sample per case, not evidence that one model is generally better.

The controlled-gap case deliberately exposed only Atlas on the first retrieval, then allowed normal hybrid retrieval. The real mini model requested one additional search, recovered Birch/conflict evidence and answered. Other live cases needed zero additional searches. This proves the extra-search path works under a controlled gap, not that the retrieval heuristic generally improves quality. Broader quality/injection evaluation remains Stage 6.

#### 3. Stop and recovery

Passed real PostgreSQL/checkpointer/Chroma probes with synthetic inference: Stop during a decision interrupts the worker; late decisions cannot publish; a committed decision response resumes under a new lease without repeating its model call; an unknown decision outcome fails without retry; source deletion during assessment prevents final generation. Existing answer checks also passed final-response recovery, cancellation/publication races, stale leases, reconnect and source mutation. Investigation interruption was injected around journal commits with lease expiry; no OS/machine crash was simulated. Provider-side cancellation/refunds were not tested or promised.

**QA-02 [P2], raw-response cleanup:** save a decision response, cancel before validation, then inspect `execution.investigation_steps[0].result`: it remains. A malformed decision containing a synthetic private marker also remained after its referenced source was deleted. Cancellation and source invalidation remove only top-level `execution.result`; they miss nested investigation results. No raw response appeared in the checked API answers and no cross-user leak was observed, but cleanup no longer meets the existing raw-result removal contract. Fix terminal cleanup to remove nested raw responses while preserving safe usage and required status metadata. Relevant code: `api/live_questions.py` cancellation, `answers/evidence.py` invalidation, and `answers/jobs.py` terminal failure/recovery cleanup.

#### 4. Privacy and permissions

Passed cross-account collection/source/run/SSE/admission/cancellation denials and direct retrieval owner validation against the real database. Existing tests reject unsupported tools, foreign collection fields, malformed queries and mixed source/index generations. Checkpoint inspection found no injected private marker. Live prompt-injection coverage was a small smoke case with explicitly hostile text; it is not a penetration-test or comprehensive prompt-injection claim. QA-02 remains a private journal retention defect.

#### 5. Limits and quota

Passed a real-storage loop with controlled evidence arriving across three retrievals: exactly two extra searches, two assessment calls and one final generation; stop reason `search_limit`. Recorded synthetic usage totalled 51 input and 33 output generation tokens across the three calls. Replays preserved one question charge; changing mode with the same key returned 409 without another charge. Dedicated admission/conversation scripts passed ownership, concurrency, retries, India-time reset and rollback checks. The multi-case QA account used a test-only allowance of 100; normal quota behavior was checked separately by the existing scripts.

#### 6. Model and failure behavior

Both configured Azure generation models worked through real adapters. All four catalog identities passed real-storage execution with synthetic responses. AWS was disabled in the local configuration, so **live Bedrock verification remains pending**; no provider settings were changed. Investigation-stage authentication, denied access, rate limit, timeout and provider-unavailable injections failed safely without automatic retries. Malformed, blocked and truncated decision responses published no answer. Frontend/backend regression checks passed.

#### 7. Usage and cost measurement

**QA-01 [P2], failed-call usage omission:** malformed/blocked/truncated decisions retain provider token counts in the raw journal response but omit `investigation_N` from API `usage`. Reproduction returned 17 input/11 output synthetic tokens per failed decision while the public usage contained only retrieval data. `answers/workflow.py` records decision usage only after successful outcome/schema validation. Cancellation after the raw response is saved has the same reporting gap. Record safe usage as part of response journaling before validation and retain it through terminal cleanup; distinguish unknown usage from zero. Successful-run per-step accounting passed.

Live QA made 12 generation requests and 8 embedding requests: **5,155 generation input tokens, 836 generation output tokens and 279 embedding input tokens**. Independent QA metering recorded calls before dispatch and results separately from application accounting. Ten mini calls used 4,274 input/468 output tokens; two nano calls used 881 input/368 output tokens. At Microsoft's published Standard Global rates (mini USD 0.75/4.50 and nano USD 0.20/1.25 per million input/output tokens), generation alone estimates to **USD 0.0059477**, excluding embeddings, discounts, taxes and deployment-specific differences. Rates were retrieved from [Microsoft's model announcement](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/introducing-openai%E2%80%99s-gpt-5-4-mini-and-gpt-5-4-nano-for-low-latency-ai/4500569); the actual Azure bill/deployment pricing was not inspected. Embedding usage is reported rather than assigned an unverified price.

The QA-only guard reserved USD 1.109589 in total using deliberately conservative byte-based input bounds plus output limits at USD 20/M generation tokens and USD 1/M embedding tokens, with a USD 4.50 dispatch cutoff under the authorized USD 5 budget. This reservation is not a billed-cost measurement or a product spending cap. Six observed end-to-end case times were 1.313–5.305 seconds; these small, differently scoped samples are not a performance benchmark.

#### Verification, artifacts and disposition

- `uv run --project apps/backend --locked python apps/backend/scripts/check.py`: lint, formatting, strict types and **138 tests passed**, including all 19 investigation cases.
- `pnpm --dir apps/web check`: lint, types, **40 tests and production build passed**.
- `check_database.py --answers-only` and `--questions-only`: passed against separate disposable databases; included real migration/checkpoint, admission, conversation, recovery and cancellation checks with synthetic models.
- Focused local probes: `.dev/qa-s504/run_qa.py` (`setup`, `offline`, `live`, `live-search`, browser API/worker modes and `cleanup`), `extended_qa.py`, and `mutation_qa.py`. Synthetic fixtures, observed outputs and cost breakdown remain in ignored `.dev/qa-s504/results.jsonl` and `cost-estimate.json`; test account credentials are confined to ignored `state.json`. These are local QA artifacts, not product commit scope.
- Removed this QA run's database and vector generations, closed its browser tab and stopped its API/frontend. No development data or credentials were changed. No staging, commit, push, PR update or merge performed.

Recommendation: fix QA-01 and QA-02 with focused regression tests, then rerun the affected persistence/cancellation/source-deletion cases before marking ready. Keep publication in draft while those defects remain; live AWS compatibility remains explicitly unverified. The incomplete comparison is a quality case to retain for Stage 6 rather than a reason to select a different model from one sample. Commit this QA record with the reviewed feature or separately as `docs(qa): record saved-source investigation validation`; this paragraph is a recommendation, not Git authorization.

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
