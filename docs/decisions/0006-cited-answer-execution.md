# ADR-006: Durable cited answers

Status: accepted for S4-02d on 25 November 2026. Owner selected polling first, catalog `gpt-5.4-mini`, and invalidation when source versions change.

Use the existing PostgreSQL question record as a queue and effect journal. A separate worker claims a five-minute lease with `SKIP LOCKED`; conditional writes reject expired/replaced leases. LangGraph runs retrieval, generation and finalization with PostgreSQL checkpoints in its own `graph` schema. Initialize those tables explicitly through the checkpointer's setup command.

A synchronous API request would tie execution to browser/request timeouts. An external broker would add another service and delivery contract before it is needed. Revisit the database queue when measured scheduling/concurrency needs justify a broker.

Checkpoints contain run IDs and phases, not source bodies or answer text. A new lease starts a separate graph attempt; the application journal determines which completed effects can be reused. This avoids treating graph checkpoints and application writes as one transaction. The graph is orchestration, not an exactly-once guarantee for Azure requests.

Persist a generation-start marker before calling Azure and the result afterward. If interrupted between these writes, fail with an unknown outcome instead of automatically paying for another generation. If the result was saved, resume validation without regenerating. Pre-generation lease recovery is bounded to three claims and can repeat a query embedding. The worker has a four-minute execution deadline; SDK retries and fallback remain disabled. Failures still consume the accepted-question allowance. Monetary caps remain deferred by the owner.

Resolve evidence from current owned PostgreSQL passages before generation and publication. Validate structured paragraphs against supplied citation labels; suppress truncated, blocked, malformed or unknown-citation output. This proves reference integrity, not factual entailment. Irrelevant/empty evidence yields an explicit insufficient-evidence answer.

Successful source refresh and deletion invalidate affected runs transactionally, remove saved answers/raw model results, and fence running workers. Failed refresh retains the last usable source. Citation reads recheck source identity/checksum. Already delivered browser content cannot be remotely erased; refreshing/reopening reads current validity. Immutable historical source retention is deferred.

The browser polls the authenticated server proxy every two seconds while active, with bounded backoff after failures. It stores the submission key before sending, so an uncertain HTTP response can be replayed without another quota charge. Polling never schedules generation. SSE can later replace delivery without changing worker ownership. Full history and follow-up context remain S4-04.

Evidence is recorded once in the [Stage 4 tracker](../delivery/stages/04-first-conversation.md). Revisit retention, cancellation, checkpoint cleanup, multi-step graph resume and stronger answer-support evaluation as those features become relevant.

S4-04 extension (26 November): conversations group existing question runs; the first admitted question creates the conversation atomically. Existing standalone questions each migrate to their own conversation. Only one queued/running turn is admitted per conversation, enforced by account admission locking and a partial unique index. Replay returns the original run before this check. No separate empty-conversation creation is needed.

Persist at most three preceding completed run IDs at admission, then re-resolve their owned, still-valid answers before retrieval and generation. Bound each turn to 800 question characters and 1,200 answer characters. Append up to 1,600 characters from the latest usable turn to the retrieval query while preserving the complete current question and existing query limits. Generation receives the bounded history as untrusted context, separate from fresh evidence. Invalidated/failed/insufficient-evidence answers are excluded. History uses capped cursor pagination; conversation titles derive from the first question without another model call.

Compared with a separate LLM query-rewriting step, this deterministic context approach adds no generation request and has simpler recovery, but topic drift and references outside the bounded history may reduce retrieval quality. Compare standalone-query rewriting or summaries later against measured follow-up failures. Historical answers must never substitute for currently valid source evidence.
