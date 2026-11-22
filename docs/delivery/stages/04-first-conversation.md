# Stage 4 — First complete conversation

| Task | Outcome | Status |
| --- | --- | --- |
| S4-01 | Accept private questions with consistent daily allowance and retries | Done — merged in PR #14 |
| S4-02 | Run authorized hybrid retrieval and an initial model through LangGraph | In progress — provider foundation complete |
| S4-02a | Model catalog, Azure/Bedrock adapters and credential configuration | Done — offline checks passed; PR review pending |
| S4-02b | Azure embeddings, Chroma and BM25 source indexing | Planned |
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

S4-01 previously upgraded the local database to `0009_question_admission`, was committed as `689f279`, and merged through [PR #14](https://github.com/NaveedWaddo/SourceThread/pull/14). The owner authorized committing/publishing S4-02a and opening its PR. `feat/model-provider-integrations` was fast-forwarded to the current main (`debefd7`) before publication, so the PR can target main without including prior-stage changes. All 50 backend tests and static checks passed again before publication. S4-02a merging and S4-02b implementation remain pending; no paid model calls were made.
