# Stage 4 — First complete conversation

| Task | Outcome | Status |
| --- | --- | --- |
| S4-01 | Accept private questions with consistent daily allowance and retries | Awaiting review |
| S4-02 | Run authorized retrieval and one model through LangGraph | Planned |
| S4-03 | Submit questions and stream cited answers in the UI | Planned |
| S4-04 | Reopen conversations and ask follow-up questions | Planned |
| S4-05 | Verify evidence integrity and execution failure recovery | Planned |

S4-01 implements question admission, stored runs and allowance inspection in the backend. The owner selected five accepted questions per day, resetting at midnight India time. `DAILY_QUESTION_LIMIT` changes the limit. A request key belongs to an account and is bound to the submitted question and collection. Replays return the same run even after the allowance is exhausted or a new day begins.

The API records `accepted` runs. Graph execution and the question UI follow in S4-02 and S4-03. [ADR-005](../../decisions/0005-question-admission.md) records the transaction and reset policy.

The backend check entry point passed, including 26 existing tests. A focused disposable PostgreSQL check passed migration upgrade/downgrade, ownership, duplicate requests, concurrent final-slot admission across collections, midnight reset, old-key replay and rollback after an insert failure. Manual API inspection remains available through the development API docs. Stage 3 UI review remains pending, and [PR #13](https://github.com/NaveedWaddo/SourceThread/pull/13) brings its merged feature branches into main.

The local Compose database was started and upgraded to `0009_question_admission`. Changes are on `codex/s4-01-question-admission`, awaiting owner review and commit.
