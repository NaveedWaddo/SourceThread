# Stage 4 — First complete conversation

| Task | Outcome | Status |
| --- | --- | --- |
| S4-01 | Accept private questions with consistent daily allowance and retries | Done — merged in PR #14 |
| S4-02 | Run authorized hybrid retrieval and an initial model through LangGraph | In progress — provider and indexing foundations implemented |
| S4-02a | Model catalog, Azure/Bedrock adapters and credential configuration | Done — merged in PR #15 |
| S4-02b | Azure embeddings, Chroma and BM25 source indexing | Done — checks passed; owner authorized integration into main |
| S4-02c | Authorized hybrid retrieval with rank fusion | Planned |
| S4-02d | Worker/LangGraph execution and saved cited answers | Planned |
| S4-03 | Submit questions and stream cited answers in the UI | Planned |
| S4-04 | Reopen conversations and ask follow-up questions | Planned |
| S4-05 | Verify evidence integrity and execution failure recovery | Planned |

S4-01 implements question admission, stored runs and allowance inspection in the backend. The owner selected five accepted questions per day, resetting at midnight India time. `DAILY_QUESTION_LIMIT` changes the limit. A request key belongs to an account and is bound to the submitted question and collection. Replays return the same run even after the allowance is exhausted or a new day begins.

The API records `accepted` runs. Graph execution and the question UI follow in S4-02 and S4-03. [ADR-005](../../decisions/0005-question-admission.md) records the transaction and reset policy.

On 18 November 2026 the owner chose hybrid retrieval for S4-02. Subsequent planning selected Azure GPT-5.4 mini/nano (2026-03-17), text-embedding-3-large (1), and AWS Nova Micro/Lite in Sydney, with Chroma/BM25 retrieval to follow. The owner reported cloud verification and approved implementation of S4-02a only. GCP is deferred. Live application-call budget remains undecided.

S4-02a adds a validated JSON catalog, optional secret-safe settings, async Azure Responses/embedding access, Bedrock Converse off the event loop, and normalized identity/usage/timing/completion results. SDK retries and provider fallback are disabled. Embeddings validate dimensions, ordering and finite values. Offline configuration inspection is `python -m sourcethread.ai`; setup is in the shared development guide. The full backend check entry point passed lint, formatting, strict typing and 50 tests (24 new offline provider cases). Provider tests use mocked HTTP/stubbed AWS and block external socket connections. No paid calls, UI checks, database changes or question execution occurred. Cloud verification remains owner-reported; live application integration is pending. Streaming and persisted run execution follow in later subtasks.

The backend check entry point passed, including 26 existing tests. A focused disposable PostgreSQL check passed migration upgrade/downgrade, ownership, duplicate requests, concurrent final-slot admission across collections, midnight reset, old-key replay and rollback after an insert failure. Manual API inspection remains available through the development API docs. Stage 3 UI review remains pending; [PR #13](https://github.com/NaveedWaddo/SourceThread/pull/13) has merged its feature branches into main.

S4-01 previously upgraded the local database to `0009_question_admission`, was committed as `689f279`, and merged through [PR #14](https://github.com/NaveedWaddo/SourceThread/pull/14). S4-02a was committed as `9f1ca6f` and merged through [PR #15](https://github.com/NaveedWaddo/SourceThread/pull/15) on 22 November 2026 at `0ae17e9`, following owner authorization. Local main was fast-forwarded and `feat/hybrid-source-indexing` created for the approved S4-02b implementation.

S4-02b adds migration `0010_hybrid_indexing`, pinned local Chroma, a separate indexing worker, bounded Azure embedding batches, persisted BM25 snapshots, compatible vector reuse, owner-only status, explicit backfill/retry and deletion/orphan cleanup. Source mutations invalidate the index transactionally; only matching, complete generations publish. All 63 backend tests, Ruff checks and strict typing passed. The focused disposable PostgreSQL/real Chroma check passed migration upgrade/downgrade/schema comparison, ownership, lease recovery/fencing, publication, reuse, provider failure/retry, refreshed passages, deletion cleanup and incompatible-profile rejection, using synthetic embeddings only. Test resources were removed. The development schema has not been upgraded; run the shared setup guide's migration command before starting updated applications. Live Azure indexing and manual UI review remain pending; no paid calls, browser checks or benchmarks ran. The owner subsequently authorized committing and integrating S4-02b into main. The branch audit found all other local and remote branch commits already included in main; no historical branch required another merge.

Next: S4-02c resolves an owner's current compatible generation, embeds a question, retrieves dense and BM25 candidates, combines their ranks with RRF, and rechecks passage/source identities in PostgreSQL before returning citation-ready evidence. Keep the existing keyword search working; LangGraph execution and saved cited answers follow in S4-02d. Agree a live-call budget before real embedding verification.
