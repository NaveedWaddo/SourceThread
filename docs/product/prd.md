# SourceThread — High-Level Product Requirements

Version: 0.1\
Date: 8 November 2026\
Status: Working draft; intentionally open to revision through design and experiments.\
Related documents: [Product brief](brief.md) · [User journeys](user-journeys.md)

## 1. Purpose and level of detail

This PRD gives us shared context for what we are building. It describes intended outcomes, capability boundaries, and observable success conditions. It does not freeze screen layouts, APIs, schemas, cloud services, or detailed release thresholds.

We will refine the relevant requirements before implementing each capability. Experiments can change a proposed design without discarding the complete product ambition.

Status meanings throughout this document:

- **Confirmed:** Explicitly selected by the owner in discovery.
- **Proposed:** Recommended behavior that makes the product concrete enough to design; open to revision.
- **Open:** A decision we deliberately have not made.

A proposed requirement is a working recommendation, not a claim that the owner explicitly approved every detail. Requirement IDs remain stable as their wording evolves.

## 2. Product and user outcome

SourceThread helps individual users investigate their private documents and web pages across different subjects. They can ask questions, compare sources, and produce answers and reports with evidence they can inspect.

The representative success task is: **compare several technical documents and produce a cited report the user can verify.** Technical material is an example corpus, not a restriction on the product's subject matter.

Two outcomes matter together:

1. A useful, reliable product that supports this investigation experience.
2. An implementation the owner understands, supported by explanations, alternatives, experiments, and measured tradeoffs across the system.

## 3. Confirmed boundaries

- Anyone may sign up, subject to usage limits.
- Each user's knowledge and conversations remain private; sharing and team collaboration are outside the current scope.
- The assistant may search saved sources, follow source links, investigate the web when requested, and produce answers and reports.
- External write actions such as editing connected documents or creating tickets are outside the current scope.
- The initial daily allowance is five accepted questions per account across collections, resetting at midnight India time. Each follow-up counts as another question. The limit is configurable. Retrying the same accepted submission counts once.
- Providers and model choices are flexible. No cloud, monthly budget, or completion date is fixed.
- SourceThread is independently deployable and does not require another learning project's backend, catalog, or database.
- Implementation milestones do not imply early public launch. Release scope and readiness will be explicitly reviewed later.

## 4. Recommended experience model

These are **proposed defaults** for design, rather than additional confirmed decisions.

| Choice | Viable approaches | Recommendation and reason | Reconsider when |
| --- | --- | --- | --- |
| Knowledge organization | Flat library; named collections; nested workspaces and collections | Start with a private library organized into named collections. It gives users visible topic boundaries without requiring two organizational levels | Actual usage demonstrates a need for nesting or more complex organization |
| Search scope | Search everything automatically; search the current collection; select sources explicitly | Default to the current collection and allow explicit source selection. Show the scope beside the question | Users frequently need comparisons across collections |
| Web access | Always browse; never browse; browse when requested | Saved sources by default, with web investigation enabled by a user request or explicit control. This preserves the confirmed boundary and makes source provenance understandable | User testing identifies a clearer interaction that preserves user control |
| Model choice | Always manual; always automatic; both | Offer Auto and explicit selection. Display which model actually produced the answer and disclose fallback | Evaluation shows Auto cannot yet make a useful selection |
| Investigation | Fixed retrieval sequence; model-directed tool loop; a combination | Use fixed access and budget checks around a bounded investigation loop. Compare against a fixed retrieval baseline to establish whether extra tool calls help | The simpler baseline performs equally well for a task, or the loop produces unnecessary work |
| Reports | Long chat messages; separately saved reports; both | Generate a structured report in the conversation and allow the user to save it as a private report | Usage shows a separate report editor is needed |
| Long-term memory | Retain nothing; automatically retain facts; user-controlled retention | Keep conversation continuity, and make cross-conversation memory explicit and controllable | Evaluation and feedback identify useful, understandable retention behavior |

These recommendations describe product behavior. They do not determine the database, framework interfaces, or service boundaries.

## 5. Functional requirements

Acceptance signals below establish high-level intent. Detailed edge cases and test fixtures will be added before implementation.

| ID | Capability and status | Intended behavior and acceptance signal |
| --- | --- | --- |
| REQ-001 | Accounts and privacy — confirmed boundary | A user can sign up and access their own content. Another user's source, conversation, report, memory, or cached result is not accessible through guessed IDs, search, or assistant tools |
| REQ-002 | Knowledge organization — proposed | A user can create and rename collections and see which collection or sources a question will use |
| REQ-003 | Add sources — confirmed capability; formats open | A user can add supported documents and web pages. The system identifies the source and shows whether processing is pending, ready, or failed; unsupported input receives an actionable explanation |
| REQ-004 | Source lifecycle — proposed | A user can refresh or remove a source. Processing failures can be retried. Removed content is excluded from new retrieval; policy for retained history, caches, backups, and derived artifacts must be specified before implementation |
| REQ-005 | Grounded questions — confirmed | A user can ask questions against their selected knowledge and receive an answer connected to supporting evidence. When the available sources do not support an answer, the gap is made explicit |
| REQ-006 | Comparison and conflicting evidence — confirmed comparison; proposed conflict behavior | The assistant can compare multiple sources, distinguish their claims, cite supporting passages, and identify material disagreement or missing information |
| REQ-007 | Inspect citations — proposed verification behavior | The user can identify the cited source and inspect the supporting passage or location. A citation must not silently resolve to unrelated content after a source changes |
| REQ-008 | Web investigation — confirmed capability; controls proposed | When requested, the assistant may investigate web sources and follow links within defined limits. Results identify external sources and distinguish them from saved knowledge. Inaccessible pages and incomplete investigations are visible |
| REQ-009 | Conversation and streaming — proposed | Answers appear progressively; users can ask follow-ups and reopen saved conversations. Running, complete, cancelled, and failed outcomes are distinguishable |
| REQ-010 | Model selection and routing — proposed, carried from the brief | Users can select an eligible model or Auto. The interface identifies the model actually used; unsupported choices and provider failures have clear outcomes. Fallback does not silently impersonate the selected model |
| REQ-011 | Memory controls — proposed, carried from the brief | Conversation context supports follow-ups. Any cross-conversation memory has visible scope and controls for inspection and removal; a fact from another user never enters the context |
| REQ-012 | Reports — confirmed capability; presentation proposed | A user can request a structured, cited report and retain it privately. Export formats and whether generation is a separate action remain open |
| REQ-013 | Daily usage — confirmed counting unit; edge policies open | Each submitted question, including a follow-up, is the usage unit. Show remaining allowance and when it resets. Enforce a configurable limit consistently, including concurrent requests |
| REQ-014 | Controlled execution and recovery — proposed | Investigation has bounded time, tool calls, and resource use. Users can stop a run; failures preserve understandable status and offer an appropriate recovery path without silently duplicating work |
| REQ-015 | Feedback and diagnostics — proposed | Users can flag an unsupported or unhelpful answer. Maintainers can associate it with the relevant run configuration and investigate it under an explicit privacy and access policy |
| REQ-016 | Provider and model management — proposed, carried from the brief | Maintainers can configure eligible models, enable or disable them, and validate integrations. A newly supported deployment can be added without redesigning the user journey; incompatible protocols may require implementation changes |

Each relevant new user request is subject to the question allowance. An agent's internal tool calls are execution steps, not new user-submitted questions, and require separate resource bounds. This internal-call treatment is proposed; final accounting rules belong in the quota design.

## 6. Quality and operational expectations

| ID | Expectation | How we will evaluate it |
| --- | --- | --- |
| NFR-001 | Evidence quality | Measure relevant evidence retrieval, citation support, answer usefulness, and behavior with missing or conflicting information |
| NFR-002 | Privacy and controlled access | Exercise cross-user access attempts across product APIs, retrieval, agent tools, memory, and caches. Treat retrieved content as data, not authorization to take actions |
| NFR-003 | Responsiveness | Measure time to first visible response and total completion time separately, with defined workloads and reported distributions |
| NFR-004 | Recovery and consistency | Exercise provider timeouts, processing failures, duplicate requests, browser disconnects, cancellation, and process restart. Specify persistence and retry semantics before implementation |
| NFR-005 | Resource and cost control | Record per-run usage where available and distinguish estimates from reported cost. Define bounds for ingestion, web investigation, model calls, and global spending before paid public operation |
| NFR-006 | Usability and accessibility | Verify critical journeys, keyboard operation, legible status, and clear empty, error, and quota states |
| NFR-007 | Operability | Identify application and model configuration for a run; provide meaningful health signals, deployment checks, and recovery procedures without indiscriminate logging of private content |
| NFR-008 | Experimental reproducibility | Record corpus, questions, prompts, model identifiers, retrieval settings, workload, and grading method for comparisons. State provider variability and other reproducibility limits |

Numeric quality, latency, scale, recovery, and cost thresholds are open. We will propose them using baseline measurements and product consequences, rather than guessing or copying reference-site claims. Privacy boundaries remain requirements even before quantitative performance thresholds exist.

## 7. Learning and comparison plan

Keep the full learning ambition from the brief: ingestion, retrieval, orchestration, tools, models, memory, caching, backend design, data storage, deployment, evaluation, and operations.

For consequential choices, document:

**Problem → concepts → viable alternatives → recommendation → experiment → results → decision and limitations.**

Prioritize comparisons that resolve an important uncertainty. Use a shared task set for competing approaches, inspect individual failures, and include cost and latency alongside quality. A model-directed workflow must demonstrate value over a simpler baseline. A cache must demonstrate correct reuse, not only speed. An implementation exercise may be valuable even if its alternative is not selected for the product.

Do not require the owner to choose every implementation detail. Explain and proceed with routine reversible choices; surface decisions that materially change product behavior, costs, access, architecture, or the learning direction. Do not treat the owner's first suggested implementation as the only valid option.

## 8. Open decisions and when they matter

| Decision | Resolve before |
| --- | --- |
| Supported formats, OCR, file/page limits, refresh behavior | Designing source ingestion |
| Collection and cross-collection search behavior | Designing navigation and retrieval scope |
| Web enablement, crawling boundaries, discovered-source storage | Implementing web investigation |
| Execution-failure refunds, cancellation and regeneration | Implementing run execution and recovery |
| Conversation persistence, report export, source-version references | Designing history and report storage |
| Memory consent, deletion, retention, provider data handling | Implementing durable memory and public data flows |
| Initial providers, models, availability, spending limits | Running paid integration experiments |
| Checkpoint store, background work, lexical index, deployment | Owning architecture/implementation tasks; PostgreSQL application storage and its foundation tooling were accepted in ADR-004 on 9 November 2026 |
| Expected load and measurable release targets | Performance planning and release validation |

Time availability, monthly budget, and completion date remain open. We can progress with documentation and local design while resolving each dependency at the appropriate time.

## 9. Delivery and release intent

Build coherent internal increments: source management, grounded conversation, investigation/reporting, model and memory capabilities, and operational validation. Their exact order belongs in the roadmap and can change with dependencies and experiment results.

Before public release, explicitly agree on the full release feature set and demonstrate its journeys, privacy boundaries, quota behavior, evaluation results, failure handling, and operating controls. No requirement is silently dropped because it is absent from the first implementation increment.

Update this PRD when experiments change product behavior. Preserve decision rationale in architecture decision records rather than accumulating contradictory recommendations here.

## 10. Next work

Use the [journeys](user-journeys.md) and [proposed architecture](../design/architecture.md) as context for the [seven-stage delivery roadmap](../delivery/roadmap.md). Begin with the [Stage 1 foundation tasks](../delivery/stages/01-foundation.md). Detail the relevant contracts and behavior before each implementation task, then implement, verify, review, and record progress. The [experiment register](../quality/architecture-experiments.md) supplies later comparative benchmarks and relevant correctness scenarios; it does not block starting implementation.
