# ADR-005 — Question admission and daily allowance

Implemented for review in S4-01. The owner confirmed five accepted questions per day with a midnight India-time reset on 18 November 2026.

Every question submission must identify an owned collection and carry a UUID `Idempotency-Key`. The key belongs to the account. A repeated key with the same normalized question and collection returns the original run. Changed content or collection receives HTTP 409. Retrying an older accepted request remains possible after exhaustion and across days.

One PostgreSQL transaction locks the account row, checks for a previous request, counts that account's accepted questions for the current India calendar day and inserts a run if allowance remains. The database clock is read after the lock. India time uses the fixed UTC+05:30 offset. The persisted `quota_day` and an account/day index support counting. A unique account/key constraint backs up duplicate protection.

The accepted run is also the usage record. Failed validation, denied ownership, exhaustion and a failed database transaction consume zero units. Every new accepted submission consumes one unit. Settings must be consistent across API instances. Raising or lowering `DAILY_QUESTION_LIMIT` changes admission using the existing count.

An atomic daily-counter table is another viable design. The run records keep admission and counting in one place at the current low daily volume. A separate ledger becomes appropriate when conversation deletion, quota refunds, subscription policies or higher-volume admission need independent accounting. Redis counters would add recovery and synchronization requirements alongside durable PostgreSQL records.

The account lock serializes submissions for one user while other accounts proceed independently. It covers only the short admission transaction. Future model calls run outside it. There is no automatic daily reset job because each day's count has a separate date.

S4-01 stores runs as `accepted`. Execution outcomes, recovery and any refund policy must be implemented alongside the LangGraph worker. Accepted records currently have no deletion endpoint. Historical evidence retention must be settled before saved answers reference refreshable sources.
