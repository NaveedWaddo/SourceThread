# SourceThread — Product Brief

Version: 0.1\
Date: 8 November 2026\
Status: Draft for review; based on the owner's discovery answers.\
Companion documents: [High-level PRD](prd.md) and [user journeys](user-journeys.md).

## 1. Product statement

SourceThread is a private conversational knowledge workspace for individual users. Users organize documents and web pages across different subjects, investigate questions, compare information across sources, and receive answers and reports connected to verifiable evidence. The assistant can search saved sources, follow source links, and investigate the web when requested.

SourceThread is inspired by ARX but is its own product. Its requirements come from the intended user experience and learning objectives, rather than from copying the reference implementation.

## 2. Problem and audience

**Primary audience:** Individual users working with their own knowledge, across different subjects.

**Problem hypothesis:** Useful information is spread across documents and web pages. Reading, comparing, and revisiting those sources takes effort, while an AI answer is difficult to trust if users cannot check its supporting evidence.

**Intended outcome:** Help a user move from scattered information to an understandable, evidence-supported answer or comparison while retaining access to the underlying sources.

The owner has selected this product direction. Broader demand and usability have not yet been validated with external users; the problem statement is a hypothesis to test through representative tasks and feedback.

## 3. Confirmed product decisions

| Area                        | Decision                                                                                                                        |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Access                      | Anyone may sign up, subject to usage limits                                                                                     |
| Workspace ownership         | Each user has private workspaces or collections                                                                                 |
| Collaboration               | No sharing or collaborative team workspaces in the currently agreed scope                                                       |
| Subject matter              | Documents and web pages across different subjects                                                                               |
| Primary task                | Investigate and compare information across sources, with cited answers                                                          |
| Agent capabilities          | Search saved sources, follow source links, investigate the web when requested, and produce answers and reports                  |
| Daily allowance             | Five accepted questions per account per day, resetting at midnight India time; configurable (confirmed 18 November 2026)       |
| Counting unit               | Each submitted question counts as one use, including a follow-up question within an existing conversation                       |
| Configurability             | The allowance must be changeable; provider and model choices must also be replaceable through an appropriate integration design |
| Provider preference         | No provider is fixed. Azure Foundry, AWS Bedrock, and other suitable services remain candidates                                 |
| Representative success task | Compare several technical documents and produce a cited report the user can verify                                              |

Public signup does not make users' content public. Cross-user access to sources, conversations, memory, or generated reports is outside the agreed behavior.

Retries of the same accepted submission count once. Rejected submissions and database rollback consume zero units. Regeneration, cancellation and execution-failure policies will be detailed with the conversation workflow. A question allowance does not by itself define a monetary spending limit.

## 4. Representative user journey

The owner accepted this example as a useful demonstration of success. Detailed behavior below is proposed for PRD refinement.

1. A user signs up and creates a private collection for a topic.
2. They add several technical documents and relevant web pages.
3. SourceThread shows processing progress and identifies any sources it could not process.
4. The user asks: “Compare these architectures and explain which handles failures better.”
5. The assistant retrieves relevant passages, inspects additional evidence where needed, and compares the designs.
6. If the user requests web investigation, the assistant can consult additional web material and identify it in the result.
7. The assistant produces a structured comparison with citations and identifies missing or conflicting evidence.
8. The user opens the supporting passages to verify the comparison, then asks follow-up questions in the same conversation.
9. Each submitted follow-up consumes another unit of the user's daily allowance.

The example uses technical documents, but the product is not restricted to technical subjects.

## 5. Product goals and candidate success measures

These measures guide later evaluation design. Numeric thresholds will be defined after representative data and baseline measurements exist.

| Goal                     | Evidence of success                                                                                            |
| ------------------------ | -------------------------------------------------------------------------------------------------------------- |
| Useful investigation     | A user can complete the representative comparison task and assess the result against a rubric                  |
| Verifiable answers       | Citations lead to identifiable evidence, and cited passages support the associated claims                      |
| Honest handling of gaps  | Missing or conflicting evidence is made visible instead of replaced with unsupported conclusions               |
| Effective retrieval      | Relevant evidence is found for representative questions, including questions requiring multiple sources        |
| Private knowledge        | Access checks demonstrate isolation between users across sources, conversations, retrieval, memory, and caches |
| Predictable usage        | The user understands the allowance, and its enforcement remains correct under concurrent requests              |
| Reliable interactions    | Processing failures, provider failures, interruption, and recovery have defined and tested behavior            |
| Understandable operation | Quality, latency, usage, and estimated or reported cost can be inspected for representative runs               |

Example measurements may include evidence recall at a fixed retrieval depth, citation support, task completion, time to first visible output, total response time, and cost per successful task. Their definitions and grading methods belong in the evaluation plan.

No accuracy, latency, scale, or cost target is adopted from the reference project's marketing claims.

## 6. Full capability direction

The earlier discussions establish a broad ambition. This list preserves those themes; it is not yet a feature-by-feature release commitment or a substitute for acceptance criteria.

| Capability area      | Intended coverage                                                                                              |
| -------------------- | -------------------------------------------------------------------------------------------------------------- |
| Knowledge management | Source ingestion, processing status, organization, updates, and deletion                                       |
| Retrieval            | ChromaDB, lexical/BM25 retrieval, rank fusion, reranking, intent routing, and evidence sufficiency experiments |
| Conversation         | Streaming answers, source citations, follow-up questions, history, and reports                                 |
| Agent workflows      | Bounded investigation, permitted tools, stopping rules, error handling, and recovery                           |
| Models               | Multiple model integrations, a model catalog, explicit model selection, routing, and defined fallback behavior |
| Memory               | Conversation context and deliberately scoped longer-term memory, with user controls to be specified            |
| Caching              | Exact and semantic cache experiments with permission, source-version, and invalidation rules                   |
| Product controls     | Authentication, private access, quotas, cancellation, and usage visibility                                     |
| Operations           | Evaluation, tracing, deployment, monitoring, recovery, and cost control                                        |

Implementation will proceed in manageable, testable increments. Those increments do not require publishing an incomplete product. The complete intended release scope and release criteria will be defined in the PRD and delivery plan.

## 7. Learning objectives and evidence

Learning across the complete system is a primary project objective. The owner wants to understand concepts, implementation, alternatives, reasons for decisions, and measurable tradeoffs across AI, backend engineering, and cloud operations.

Use this pattern for consequential decisions:

**Concept → alternatives → experiment → measurements → decision → limitations.**

For each significant component:

1. Explain the problem it solves and the relevant concepts.
2. Identify plausible alternatives and their expected tradeoffs.
3. Implement a bounded comparison where measurement can resolve uncertainty or deepen understanding.
4. Record the dataset, configuration, environment, workload, and measurement method.
5. Inspect failures as well as aggregate results.
6. Document the chosen approach, costs, limitations, and conditions for reconsidering it.

| Learning area        | Example comparison or experiment                                             | Example evidence                                                 |
| -------------------- | ---------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| Retrieval            | Dense search vs. BM25 vs. combined retrieval; reranking enabled vs. disabled | Evidence recall, ranking quality, latency, answer support        |
| Agent behavior       | Fixed retrieval workflow vs. bounded tool-driven investigation               | Task completion, tool calls, failure modes, latency, cost        |
| Model selection      | Different models on comparable tasks and evidence                            | Rubric scores, provider errors, response time, token usage, cost |
| Memory               | Recent context vs. summaries vs. selected longer-term facts                  | Follow-up correctness, stale-memory errors, context size         |
| Caching              | Uncached responses vs. exact/semantic caching                                | Hit rate, inappropriate reuse, latency, invalidation correctness |
| Backend and recovery | Concurrent requests, interruptions, retries, and restart scenarios           | Lost or duplicated work, quota correctness, recovery behavior    |
| Cloud operations     | Representative deployment and load experiments                               | Resource use, latency, availability signals, recovery time, cost |

These are proposed experiments, not promises that every alternative will become a production subsystem. Quantitative results must come from documented measurements or clearly attributed external evidence. Where a tradeoff is qualitative, explain it without inventing a numerical score.

Maintain separate development and held-out evaluation cases where feasible. Repeat variable measurements and report the limits of small samples. The evaluation plan will define the exact methods.

## 8. Current technical direction

These choices carry forward the latest discussions; they are not all confirmed by detailed design or feasibility testing.

| Area                          | Direction and status                                                                                               |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Backend                       | Python with FastAPI                                                                                                |
| Orchestration                 | LangGraph for this project; application-specific retrieval, tools, routing, and policies remain our responsibility |
| Retrieval                     | ChromaDB plus a lexical retrieval component; detailed design and comparison experiments remain ahead               |
| Frontend                      | Next.js/TypeScript with pnpm; accepted in ADR-004 on 9 November 2026; implementation pending |
| Application database          | PostgreSQL with SQLAlchemy/Psycopg and Alembic; accepted in ADR-004 on 9 November 2026; implementation pending |
| Checkpoint and memory storage | Undecided; distinguish graph execution state, product records, and longer-term memory in the design                |
| Models and serving providers  | Undecided; use clear integration boundaries and verify each provider's capabilities                                |
| Hosting and cloud             | Undecided                                                                                                          |
| Future custom runtime         | A separate Go application after gaining experience with SourceThread                                               |

Changing providers may require access configuration, adapter work, and compatibility testing. Flexibility is a design objective, not a promise that every model or provider can be swapped without code changes.

SourceThread owns its application, data, model catalog, and deployment. Future learning projects must be able to run independently of it. Lessons and evaluation examples may be reused without creating mandatory shared runtime services.

## 9. Boundaries and constraints

- **No sharing:** Current scope is private individual use, even though signup is public.
- **Agent authority:** Current scope covers investigation and generated answers/reports. Editing external documents, creating tickets, sending messages, or other external actions have not been selected.
- **Learning depth:** Technology choices should serve the use case and learning objectives; they should not be restricted to tools the owner already knows.
- **Time:** Weekly availability and a target completion date are undecided.
- **Spending:** Monthly hosting, inference, and experiment budgets are undecided. This is not authorization for unlimited spending or provisioning.
- **Scale:** Expected user count, simultaneous usage, corpus size, and document limits are undecided.
- **Release:** Public release readiness depends on agreed product and operational criteria, not merely the first successful answer.

## 10. Questions to resolve in the PRD and design

| Topic                   | Required decision                                                                                                                   |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Input sources           | Supported file formats, scanned documents/OCR, page fetching rules, size limits, and update behavior                                |
| Organization            | Meaning of workspace vs. collection; cross-collection search and source selection                                                   |
| Web investigation       | How users enable it, whether following links can leave the original site, and whether discovered pages are saved                    |
| Reports                 | Report structure, saved-report behavior, and export formats                                                                         |
| Memory and privacy      | What persists, what users can inspect or delete, retention, and provider data handling                                              |
| Quotas                  | Exact initial default within the three-to-five range, reset timezone, failure/cancellation accounting, and retry/regeneration rules |
| Cost controls           | Per-run resource limits, experiment budgets, and a global spending policy beyond question counts                                    |
| Model experience        | Initial models/providers, user selection, automatic routing, and fallback disclosure                                                |
| Agent behavior          | Available tools, investigation limits, clarification behavior, and evidence-gap handling                                            |
| Quality and performance | Evaluation corpus, grading rubric, baseline measurements, and release thresholds                                                    |
| Interface               | Primary screens plus empty, loading, error, limit-reached, and recovery states                                                      |
| Operations              | Deployment region, environments, monitoring, backup/restore, and account recovery                                                   |

## 11. Next step

The [high-level PRD](prd.md) and [user journeys](user-journeys.md) provide adaptable working context, stable requirement IDs, and observable acceptance signals. The [proposed architecture](../design/architecture.md) and [decision register](../decisions/README.md) explain implementation direction. Follow the [seven-stage roadmap](../delivery/roadmap.md), beginning with foundation planning and small sequential tasks. Verify correctness during implementation; use the [experiment backlog](../quality/architecture-experiments.md) for comparisons once working paths exist. Refine each subsystem before building it and agree on full release scope before release validation.

## 12. Context and provenance

Confirmed decisions come from the owner's discovery responses in this conversation. Technical direction and broader capability themes come from the supplied prior discussions, with the latest Python/LangGraph and independent-project decisions taking precedence over earlier custom-Python-runtime and shared-backend recommendations.
