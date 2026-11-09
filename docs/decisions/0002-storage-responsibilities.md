# ADR-002: Separate authoritative product records from retrieval indexes

Date: 8 November 2026

Status: Proposed for the complete storage topology. The PostgreSQL application-store choice and SQLAlchemy/Psycopg/Alembic foundation were accepted on 9 November 2026 in [ADR-004](0004-foundation-toolchain-and-development-contracts.md). Other choices in this record remain proposed unless separately confirmed.

## Context

Ownership, source versions, conversations, quotas, runs, and reports are related product records. Dense and lexical indexes are derived representations. The owner wants Chroma and hybrid retrieval experience; choosing an application database must not silently remove that learning objective.

## Alternatives

| Option | Benefit | Consequence |
| --- | --- | --- |
| PostgreSQL + Chroma + lexical adapter + object storage | Explicit transactional authority; independent retrieval learning; distinct raw/derived data roles | Multiple stores require version manifests, reconciliation, and cleanup |
| MongoDB + Chroma + lexical adapter + object storage | Document-modeling experience and aggregate-oriented records | Must deliberately design references, multi-record updates, and ownership/quota consistency |
| PostgreSQL including vector and text retrieval + object storage | Fewer independently operated data systems | Different retrieval learning scope; lexical scoring implementation must be identified precisely |
| Separate search platform for dense and lexical retrieval | More search behavior under one search system | Additional search-platform commitment and a shift from the planned Chroma experiment |

## Recommendation

Use the first option as the working architecture. Keep application truth in PostgreSQL; use JSONB for flexible metadata when useful. Store source artifacts in private object storage, vectors in Chroma, and lexical search behind a replaceable adapter. Persistent LangGraph checkpoints can use PostgreSQL under separate engine-managed tables without becoming the product history schema.

The reason is the consistency model for our records, not the owner's prior PostgreSQL experience. We are not claiming MongoDB cannot implement this system or that PostgreSQL is faster without measurements.

Select a reasoned working lexical implementation when building retrieval; compare alternatives after a runnable path exists, in line with the delivery roadmap. An embedded BM25 snapshot and a separate search service have materially different memory, update, and operating behavior. Record uncertainty instead of claiming an unmeasured winner.

## Consequences

There is no cross-store transaction covering object storage, PostgreSQL, Chroma, and lexical indexes. Source activation must publish a verified version manifest; retries and orphan cleanup must be designed. Derived indexes are rebuildable only while the required source artifacts and configuration remain available.

Redis, if used, accelerates eligible caches or coordination. Durable daily allowance, run outcomes, and conversation history remain in the application authority.

## Evidence and next check

The rationale follows the required consistency operations and preserved learning goals. [EXP-02 and EXP-04](../quality/architecture-experiments.md) examine retrieval and index activation. The [architecture](../design/architecture.md) links official component documentation. No database comparison benchmark has been run.

If document modeling itself becomes a priority, compare a bounded MongoDB alternative on representative aggregate updates and concurrent quota admission before changing the authority. Do not maintain both authoritative implementations merely to avoid choosing.

## Reconsider when

Measured access patterns favor a different aggregate model, index operations dominate the workload, storage cost becomes unacceptable, or the owner explicitly changes the learning objective. Any change needs a data migration and ownership plan, not just a library substitution.
