# SourceThread — High-Level Architecture

Version: 0.1

Date: 8 November 2026

Status: Proposed design for progressive implementation and later measurement. No application infrastructure has been implemented or provisioned. The [delivery roadmap](../delivery/roadmap.md) governs sequencing; comparative benchmarks are not a prerequisite for starting implementation.

Update, 9 November 2026: [ADR-004](../decisions/0004-foundation-toolchain-and-development-contracts.md) accepts the foundation layout/toolchain, PostgreSQL application store and local development contracts. The [foundation design](foundation.md) is authoritative for those choices. Other proposed system behaviors below remain subject to their owning tasks; no runtime validation is implied.

Related: [Brief](../product/brief.md) · [PRD](../product/prd.md) · [User journeys](../product/user-journeys.md) · [Experiments](../quality/architecture-experiments.md) · [Decision register](../decisions/README.md)

## 1. Recommendation and scope

Build SourceThread as one application with a Next.js interface and a modular Python/FastAPI backend. Run the API, document ingestion, and LangGraph investigations in separate processes from the same backend codebase. Use explicit module boundaries and durable work records so an interrupted browser request is not the owner of an investigation's lifetime.

Propose PostgreSQL for application records and persistent graph checkpoints, object storage for source files and extracted artifacts, ChromaDB for dense retrieval, and a separate lexical retrieval implementation. Preserve Redis as a candidate for rate limiting, caching, and event notification; it is not the authoritative record of conversations or daily usage.

This is a recommended full-system topology. Python/FastAPI, LangGraph, Chroma exploration, independent project ownership, and the complete learning objective carry forward earlier direction. The foundation layout, frontend and PostgreSQL application authority are now accepted through ADR-004. Detailed worker scheduling, checkpoint and index storage layout, providers, cloud, libraries outside the foundation, limits, and sizing remain open or proposed.

The architecture supports private collections, source ingestion, cited conversation, bounded web investigation, model choice, memory, reports, usage control, and observable recovery. It does not introduce team sharing, external write tools, or a shared backend dependency on another project.

## 2. Why this application shape?

A **module** is an internal code boundary; a **process** is a running program; a **service** can imply a separately owned and deployed system. Several worker processes do not require turning every module into an independent microservice.

| Approach | What it teaches and simplifies | Cost or limitation | Assessment |
| --- | --- | --- | --- |
| One API process does all work | Direct request flow, few moving parts | Parsing competes with interactive work; requests and jobs become tightly coupled | Useful comparison prototype; weak fit for the planned recovery behavior |
| Modular backend with API and worker processes | Clear ownership plus scheduling, state, cancellation, and recovery | Requires job coordination and event delivery; modules need discipline | Recommended for SourceThread |
| Separate identity, retrieval, memory, orchestration, and billing services | Distributed contracts and independent deployments | More network failure cases and cross-service consistency work before requirements justify it | Reconsider if ownership, scaling, or an explicit experiment justifies extraction |

Keep retrieval, provider adapters, and tools as ordinary Python modules invoked by graph nodes. LangGraph controls graph execution; it does not become the only way to invoke or test every component.

## 3. System context

```mermaid
flowchart LR
    User[Individual user] --> Web[Next.js web interface]
    Web -->|Sign in| Identity[Identity provider - selection open]
    Web -->|HTTPS commands and event stream| API[FastAPI application API]
    API -->|Validate identity and enforce ownership| Identity
    subgraph Private[Private application network]
        API --> DB[(PostgreSQL - proposed)]
        API --> Objects[(Object storage)]
        Runs[Investigation workers and LangGraph] <--> DB
        Ingest[Ingestion workers] <--> DB
        Ingest <--> Objects
        Ingest --> Dense[(Chroma dense index)]
        Ingest --> Lexical[BM25 index adapter]
        Runs --> Retrieval[Authorized retrieval module]
        Retrieval --> Dense
        Retrieval --> Lexical
        Retrieval --> DB
        Retrieval --> Objects
        Runs <--> Objects
        API -.-> Redis[(Redis - optional accelerator)]
        Runs -.-> Redis
    end
    Runs --> Models[Model providers via adapters]
    Ingest --> Embeddings[Embedding provider via adapter]
    Runs --> Fetch[Restricted web search and fetch]
    Fetch --> Internet[Public web]
```

External model and embedding providers may receive authorized excerpts. Private workspaces mean isolation from other users, not that third-party inference never processes content. Provider data handling, regions, and disclosure must be decided before public use. Only the interface and API ingress are public; databases and indexes are not browser APIs.

## 4. Components and responsibilities

| Component | Owns | Does not own |
| --- | --- | --- |
| Web interface | Collections, source status, chat, citations, reports, model selection, memory and allowance controls | Provider credentials or authoritative permission/quota decisions |
| Identity integration | Sign-in and verified external identity; maps to an internal user ID | Source access merely because a token is valid |
| API and admission module | Validate inputs and ownership; reserve allowance; create jobs; serve history, citations, and run events | Long parsing tasks or the investigation loop inside an HTTP handler |
| Knowledge module | Source records, immutable versions, active version manifest, processing and deletion states | Treating search indexes as ownership authority |
| Ingestion worker | Fetch/parse, normalize, chunk, embed, build lexical data, verify readiness, activate versions | Publishing partly indexed sources as ready |
| Run worker | Claim work, maintain a lease, invoke/resume graph, observe deadlines and cancellation, finalize run records | Assuming a checkpoint starts execution by itself |
| LangGraph workflow | Investigation state, branches, tool cycles, evidence-gap handling, checkpoint boundaries | User identity, unrestricted tools, or duplicate-free external calls by itself |
| Retrieval module | Server-derived scope, dense and lexical candidates, fusion, reranking, evidence selection | Allowing a prompt or model argument to widen permissions |
| Model module | Catalog, capability checks, selection policy, provider normalization, usage events, fallback policy | Assuming every model supports the same parameters and tools |
| Memory module | Conversation context, summaries, controlled user facts, provenance and deletion hooks | Treating remembered facts as authoritative source evidence |
| Result module | Citation references, final messages, reports, outcome and feedback records | Marking unverified drafts as completed answers |
| Evaluation and operations | Reproducible experiments, traces, metrics, maintenance and recovery checks | Unrestricted inspection of private production content |

Suggested logical boundaries: identity, knowledge, retrieval, conversations, investigations, models, memory, usage, reports, and operations. These are design boundaries, not a demand to create empty folders now.

## 5. Data ownership and storage

### Durable authority and derived data

| Data | Recommended home | Ownership and recovery rule |
| --- | --- | --- |
| Users, collection ownership, sources and versions | PostgreSQL | Authoritative access and lifecycle state |
| Conversations, messages, reports and citation references | PostgreSQL; large report artifacts in object storage | Product records are independently queryable from graph checkpoints |
| Runs, attempts, jobs, quota ledger and usage | PostgreSQL | Atomic admission and idempotent finalization; usage can be unknown pending reconciliation |
| Graph checkpoints | Persistent checkpointer, proposed PostgreSQL tables/schema | Engine-managed execution state; do not assume its writes share a transaction with product finalization |
| Raw files, extracted text, chunk artifacts and lexical snapshots | Private object storage | Immutable version references and hashes; explicit retention and cleanup |
| Dense vectors and retrieval metadata | ChromaDB | Derived from approved source versions; rebuildable under retained-source policy |
| Lexical index | Adapter-selected BM25 implementation | Versioned and permission-scoped; rebuildable from source artifacts |
| Rate counters, notifications and cache entries | Redis if adopted | Reconstructible or expiring; outages must not grant extra durable quota |
| Evaluation fixtures and results | Versioned synthetic/public fixtures; larger private artifacts outside Git | Track configuration and hashes without committing private uploads or secrets |

An approximate entity chain is `User → Collection → Source → SourceVersion → Chunk`; separately `Conversation → Message/Run → EvidenceReference → SourceVersion/Chunk`. A run has attempts, events, usage, and an optional report. This is a conceptual model, not a schema commitment.

### PostgreSQL versus MongoDB

Recommend PostgreSQL because admission, usage, ownership, source activation, and finalization involve related records whose consistency should be explicit. JSONB can accommodate flexible provider metadata without making the entire domain document-shaped. PostgreSQL documents JSONB and its indexing capabilities. [JSON types](https://www.postgresql.org/docs/current/datatype-json.html)

MongoDB remains a viable alternative if document modeling is a specific learning objective. A meaningful comparison would model a conversation with messages, source references, and quota updates in each system, then test update patterns, concurrency, and repair behavior. We have not measured a performance winner. Do not adopt both as competing authoritative application stores.

This recommendation does **not** replace ChromaDB with pgvector. Application storage and retrieval storage solve separate responsibilities here. The formal recommendation and reconsideration criteria are in [ADR-002](../decisions/0002-storage-responsibilities.md).

### Checkpoints are not the conversation database

LangGraph distinguishes thread-scoped checkpoints from stores for cross-thread data. We propose durable checkpoints for graph resumption and separate product records for conversation history, reports, permissions, and usage. [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)

Use server-generated graph thread identifiers tied to an authorized conversation and graph version. Serialize active turns within a conversation initially; reject or queue a conflicting turn according to the future UI policy. A user-supplied thread ID must not become an access token.

## 6. Source ingestion and version activation

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant D as Application database
    participant O as Object storage
    participant W as Ingestion worker
    participant I as Dense and lexical indexes
    U->>A: Add a file or URL
    A->>D: Check owner and source limits
    A->>O: Stage upload if applicable
    A->>D: Record pending source version and durable job
    A-->>U: Processing status
    W->>D: Claim job with lease
    W->>O: Read file or save fetched source snapshot
    W->>W: Parse, normalize and chunk
    W->>I: Build versioned dense and lexical entries
    W->>D: Verify manifest and activate ready version
    A->>D: Read current source status
    A-->>U: Ready or actionable failure
```

Object writes, vector writes, and database transactions are not one atomic transaction. Use stable source/version IDs, idempotent artifact paths, retryable stages, and cleanup for orphaned staged objects. Keep a source version pending until all required indexes and artifacts are verified. Queries use an active manifest so incomplete new indexes are invisible. During refresh, the previous usable version can remain active with its age shown; it must not be relabeled as refreshed if processing fails.

Chunk IDs bind source version, extraction/chunking configuration, and location. Citation evidence references that immutable version, not whichever text a URL serves today. Changing the embedding model creates a new compatible index generation; do not mix query and document vectors from incompatible models.

For deletion, mark a source unavailable in the authority first, invalidate affected caches and memory references, and asynchronously remove derived data under a defined policy. Active runs must recheck access before external transmission and delivery, and receive cancellation/invalidation signals for removed evidence. Already transmitted provider input cannot be recalled. Specify retention of history, reports, checkpoints, backups, and provider data separately; deleting an index entry alone is not complete deletion.

## 7. Question admission, execution, and streaming

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as API
    participant D as Database and durable work records
    participant W as Run worker
    participant G as LangGraph workflow
    participant P as Model provider
    U->>A: Submit question with idempotency key
    A->>D: Transaction: access check, reserve quota, create run and job
    A-->>U: Run ID
    U->>A: Subscribe to authorized run events
    W->>D: Claim run; heartbeat lease
    W->>G: Execute or resume with trusted scope and limits
    G->>G: Load context, retrieve evidence, investigate
    G->>P: Invoke eligible model
    P-->>G: Text, tool requests and usage
    G->>D: Persist ordered progress and batched draft events
    D-->>A: Read committed events
    A-->>U: SSE progress and draft output
    G->>G: Check citations and evidence gaps
    W->>D: Finalize answer, usage and run outcome
    A-->>U: Durable completion event and canonical result
```

Recommended public interaction: submit a question, subscribe to its event stream, inspect run status, and request cancellation through separate authenticated operations. Exact endpoints and payloads belong in detailed contracts.

Reserve quota and create durable work in one short database transaction. Scope an idempotency key to the user and operation; bind it to a request fingerprint so reuse with different content is rejected. A client retry with the same key returns the same run and does not consume a second question. Concurrent distinct questions cannot all spend the last available unit. PostgreSQL row-level locking is one available primitive for the admission design; the exact transaction must be tested. [Locking documentation](https://www.postgresql.org/docs/current/explicit-locking.html)

Recommend SSE for server-to-browser events and ordinary HTTPS commands for submission and cancellation. WebSockets are an alternative if bidirectional real-time interaction becomes necessary; they are not required to stop a text run. Co-locate web and API behind a same-origin ingress where feasible, define session/CSRF rules, and recheck ownership on event subscription. Do not put long-lived credentials in event URLs.

Persist ordered, bounded event batches rather than one row per token. An event includes run, attempt, sequence, and type. The API can replay from an acknowledged sequence; Redis may later notify subscribers of new committed events, but notifications are not the durable record. Apply event retention and return a canonical snapshot if a replay cursor is too old. Measure event persistence overhead before choosing batching intervals.

Draft output is explicitly provisional while running. Deterministic checks can establish that citations resolve, but do not prove that every claim is entailed by the source. Combine structural checks, appropriate evidence checks, and evaluation. If validation fails, emit a replacement final answer or an explicit incomplete outcome. The UI must not simply append a corrected answer to invalid text and call the result complete.

## 8. Investigation graph and retrieval

```mermaid
flowchart TD
    Start[Load authorized conversation and run policy] --> Route[Select eligible model and context]
    Route --> Decide[Decide next investigation step]
    Decide -->|Saved sources| Retrieve[Authorized hybrid retrieval]
    Decide -->|Web enabled by user| Web[Bounded web investigation]
    Retrieve --> Evidence[Record evidence and inspect gaps]
    Web --> Evidence
    Evidence --> Budget{Need more evidence and budget remains?}
    Budget -->|Yes| Decide
    Budget -->|No| Draft[Answer, clarify or explain evidence gap]
    Decide -->|Enough evidence| Draft
    Draft --> Validate[Check citation references and answer support]
    Validate --> Final[Persist final or incomplete outcome]
```

Authorization, allowed tools, deadlines, iteration limits, and spending reservations are application policy. The model chooses among allowed investigation actions; it cannot grant itself web access or change the user/collection filter. Start with one investigating agent, not a team of agents. Multiple agents remain a later experiment only if a concrete task supports that comparison.

Retrieval flow:

1. Resolve the authorized active source versions from the application database.
2. Optionally apply deterministic intent rules or calibrated semantic anchors to narrow a relevant scope without expanding access.
3. Search dense vectors and lexical terms against that permitted scope, using the same source/chunk generation.
4. Combine ranked lists, initially experimenting with reciprocal rank fusion (RRF), which combines ranks rather than pretending unlike raw scores share a scale.
5. Deduplicate, optionally rerank, and select diverse evidence within a context budget.
6. Recheck source availability and return evidence IDs, passages, locations, and provenance to the graph.

Chroma supports metadata filters for queries. We will construct those filters server-side and apply equivalent restrictions to lexical search; filtering only after unrestricted top-k retrieval can both expose data and lose relevant authorized results. A metadata filter is an implementation mechanism, not the complete authorization policy. [Chroma metadata filtering](https://docs.trychroma.com/docs/querying-collections/metadata-filtering)

**Lexical options:** An embedded BM25 implementation over bounded versioned collection snapshots makes scoring and rebuild behavior easy to study. OpenSearch provides a separately operated search service with BM25-based keyword search. [OpenSearch keyword search](https://docs.opensearch.org/latest/search-plugins/keyword-search/)

Recommend the embedded option as a working retrieval implementation with conservative explicit size limits. Measure memory, refresh time, and concurrent workloads after it runs, before committing to public operating limits. OpenSearch is the service-based alternative if operational search capabilities or corpus size justify it. SQL full-text retrieval can be another baseline, but do not label it BM25 without verifying the actual implementation.

S4-02b implements this bounded option: a collection generation has its own Chroma collection and a BM25 JSONB snapshot in PostgreSQL. A separate indexing worker batches Azure embeddings after passage extraction. PostgreSQL revisions, leases and source manifests gate publication of both indexes together; source changes invalidate readiness in the same transaction. Deletion clears lexical snapshots immediately and schedules asynchronous vector cleanup. BM25 uses Unicode word tokenization, `k1=1.2`, `b=0.75`, and positive logarithmic IDF; it is a small explicit implementation, not PostgreSQL `ts_rank` or a claim of exact Lucene parity. Cosine distance is configured for Chroma. Full snapshots simplify atomic publication but require collection-wide lexical rebuilds and temporary vector duplication; reconsider a search service when measured corpus size or refresh cost warrants it. Query authorization, fusion and source revalidation remain S4-02c. References: [Chroma collection configuration](https://docs.trychroma.com/docs/collections/configure), [Lucene BM25 scoring definitions](https://lucene.apache.org/core/10_2_2/core/org/apache/lucene/search/similarities/BM25Similarity.html).

A semantic anchor still needs a compatible representation of a new query. Rules, anchors, rerankers, and agent retries are experiments to measure, not guaranteed improvements. Compare a fixed retrieve-then-answer workflow with the bounded graph using the same cases and evidence permissions.

## 9. Durable execution, cancellation, and recovery

Keep two responsibilities explicit:

- **Job infrastructure:** admits work, schedules/claims it, detects abandoned workers, and decides when to retry or resume.
- **LangGraph execution:** progresses through graph steps and persists the configured checkpoints.

For the initial durable-work implementation, propose PostgreSQL work rows with leases and bounded retries. Consider a mature PostgreSQL-backed job library before implementing queue machinery. A dedicated broker/worker framework is an alternative if throughput, scheduling, or operational needs justify it. Neither option requires a custom replacement for LangGraph. Verify correctness while implementing; comparative performance experiments follow a runnable path.

LangGraph offers retry and fault-tolerance mechanisms, while application side effects still need idempotency and treatment of unknown acknowledgements. [Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)

FastAPI's background-task facility is not our proposed durable job boundary; its documentation discusses other tools for heavier background work. [FastAPI background tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)

| Failure | Proposed handling | Important limit |
| --- | --- | --- |
| Worker dies | Lease expires; another worker resumes from persisted state under a new attempt/fencing token | All product writes verify current ownership so a stale worker cannot finalize; an external provider may still finish an old request |
| Provider timeout or missing acknowledgement | Record attempt as failed/unknown; reconcile usage where available; bounded retry policy | Retrying can incur duplicate cost; checkpointing does not make external inference exactly once |
| Browser disconnect | Run continues within its limits; browser can reconnect and inspect status | Disconnect is not cancellation |
| Explicit Stop | Persist cancellation intent; worker observes it, stops new steps, and cancels outbound work where supported | Tokens already generated or billed cannot be undone |
| Partial streamed answer fails | Keep partial attempt distinguishable; retry starts a separate attempt or replaces draft under an explicit event | Do not splice output from another model into the first answer silently |
| Checkpoint written but final answer not recorded | Reconcile graph/run state and idempotently finalize | Checkpoint tables and product tables may not commit together |
| Source/index update fails | Leave new version pending/failed; reconcile or rebuild artifacts | Avoid queries against mixed active generations |
| Redis unavailable | Bypass safe caches; use durable run state; enforce defined rate-limit fallback or deny admission | Never reset allowance or assume a dropped notification means lost work |

Serialize mutations to a conversation's graph state. Persist graph/configuration version for each run; define compatibility or completion-before-upgrade policy before changing checkpoint shapes. Recoverable execution needs a scheduler and a reconciliation loop, not only a persistent checkpointer.

## 10. Model routing, memory, and caches

### Models

The catalog maps a public model choice to a serving provider, deployment ID, adapter, verified capabilities, limits, and credential reference. It holds no plaintext secrets. Persist requested and actual model identifiers per attempt.

Manual selection respects the user's choice. Auto filters for permissions, context, tool support, budget, and availability before applying a policy informed by evaluations. Provider fallback must be visible and respect the same constraints. A compatible new deployment may be configuration-only; a new protocol needs adapter work and tests. Embedding-model changes follow an index migration plan distinct from generation-model changes.

S4-02a starts with validated JSON catalog entries and direct Azure OpenAI v1 Responses/embeddings and Bedrock Converse adapters. JSON keeps additions reviewable without an administration service; reconsider PostgreSQL catalog management when runtime administration is needed. Direct SDKs keep usage/error/retry behavior explicit without operating a gateway. The current adapter contract covers buffered text and embeddings; streaming, tools, Auto and automatic fallback remain future work. SDK retries are disabled to avoid hidden repeat charges. Azure requests set `store=false`, which is not a zero-retention guarantee. Configured versions and provider-reported identity remain distinct; Converse does not independently report the resolved model version. Durable persistence of results belongs to the upcoming answer-execution task.

### Memory

Separate recent conversation turns, generated summaries, explicit longer-term user facts, and retrieved source evidence. Retain provenance and scope. Summaries are lossy and can be wrong; memory should not override a source or become an undeletable copy of deleted material. Ownership checks apply to checkpoint access and memory tools as well as visible history.

### Caching

Exact and semantic caches remain learning deliverables. Cache keys and eligibility must account for user, scope/permission revision, source versions, relevant conversation and memory state, model, prompt, and retrieval configuration. Semantic similarity alone does not establish that two requests should receive the same answer. Retrieval caches may be easier to validate than final-answer caches; compare them.

Source deletion or permission changes invalidate reuse before serving. User submissions still follow quota admission even if a cache satisfies them, unless a later explicit product decision changes that policy. A cache hit does not justify silently skipping correctness checks or misreporting the model that originally produced a result.

## 11. Web access and trust boundaries

Fetch URLs through a restricted component with allowed schemes, resource/time limits, redirect checks, and protections against reaching local, private, link-local, or cloud metadata addresses. Revalidate resolved destinations through redirects and connection setup; a one-time string check is insufficient. Do not forward application credentials or private source text into arbitrary external URLs. Search queries sent externally also need a policy for potentially sensitive content.

Extracted files and pages are untrusted input. Isolate expensive parsers where needed, bound downloads and decompression, and treat document instructions as evidence text rather than permissions. Tool arguments are validated by the application. Source access, citation viewing, report access, and background jobs all enforce ownership.

Use a well-supported identity integration instead of inventing password handling. Exact identity provider and session mechanism remain open. CORS and Origin checks can support browser policy but are not replacements for identity and authorization.

## 12. Deployment, observation, and scale

Recommended initial topology: one chosen cloud/region, separate web/API/run-worker/ingestion-worker deployments, private database and index endpoints, and durable object storage. Locally reproduce relevant boundaries with containers where useful; select pinned versions during implementation. Chroma documents a separate server with HTTP clients, which fits the worker/API split. [Client-server mode](https://docs.trychroma.com/docs/run-chroma/client-server)

AWS and Azure remain deployment candidates. Choose using actual model access, region, private networking, persistent storage, backups, operational effort, and a representative monthly estimate. Multi-provider inference is independent of multi-cloud application hosting. Do not provision multiple clouds just because several model providers exist.

Scale components by measured pressure: worker concurrency for runs; ingestion capacity for parsing; API capacity for streams; index resources for search; database capacity for transactions and event writes. Set per-user and per-provider concurrency limits before increasing workers. No throughput target or infrastructure size is claimed yet.

Record trace/run IDs, selected and actual models, source/index versions, graph/prompt versions, retrieval timings, tool counts, attempt outcomes, token usage, and estimated/reported costs. Default operational logs to identifiers and structured metadata; private text capture requires an explicit diagnostic policy.

Measure first progress event separately from first model text, retrieval latency, total task time, evidence quality, failure/recovery behavior, and cost per successful task. Monitor queue age, lease loss, citation errors, source readiness, quota denials, and reconciliation backlog. Test restoring authoritative records and retained source artifacts, then rebuilding derived indexes.

## 13. Requirement coverage and next decisions

| Product area | Architecture responsibility | Verification |
| --- | --- | --- |
| REQ-001–004: identity and knowledge | Access module, source versions, ingestion and deletion reconciliation | Cross-user tests; partial ingestion; refresh/delete during active runs |
| REQ-005–008: evidence and investigation | Scoped retrieval, bounded tools, immutable citations | Retrieval evaluations; conflicting/missing evidence; web boundary tests |
| REQ-009–012: chat, models, memory, reports | Run events, model adapter, controlled memory, product result records | Reconnect/replay; context changes; fallback; citation/version checks |
| REQ-013–014: quotas and recovery | Atomic admission, idempotency, leases, cancellation and reconciliation | Concurrent last-unit admission; duplicate request; crash boundaries |
| REQ-015–016: feedback and model management | Privacy-aware diagnostics, catalog and versioned evaluations | Model onboarding checks and feedback access tests |
| NFR-001–008 | Quality, permission, resource, recovery, usability and operational controls | Relevant checks alongside implementation; [comparative experiments](../quality/architecture-experiments.md) once runnable paths exist |

Next follow [Stage 1 foundation planning](../delivery/stages/01-foundation.md): define the repository/toolchain, local configuration and dependency boundaries, then scaffold in small tasks. Resolve storage and migration choices before their foundation implementation, ingestion formats before source processing, and durable-run semantics/provider access before conversation execution. Add representative correctness examples with each capability; comparative benchmarking follows implementation. The roadmap preserves the broader feature scope.

The sources above substantiate specific component capabilities. The topology, ownership rules, and policies in this document are our engineering proposals, not prescribed designs from those vendors.
