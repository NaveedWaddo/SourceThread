# Architecture experiments and initial evaluation scenarios

Date: 8 November 2026

Status: Deferred comparison backlog, primarily for Stage 6. No experiments have run; no benchmark results are claimed.

Related: [Architecture](../design/architecture.md) · [Decision register](../decisions/README.md) · [Delivery roadmap](../delivery/roadmap.md)

## 1. Method

The owner's updated sequence is to implement useful working paths before systematic comparative benchmarks or latency optimization. This register is not a prerequisite for foundation work. Correctness and recovery scenarios inform checks alongside the relevant implementation; broader comparisons run when their subjects exist, primarily in Stage 6. A bounded feasibility investigation is appropriate earlier only when it resolves a concrete blocker.

When comparisons begin, use deterministic mock providers for infrastructure behavior and a small public or synthetic corpus for evidence quality. Add controlled real-provider checks only after account access and spending bounds are established.

Keep corpus hashes, query IDs, expected evidence, model/deployment identifiers, prompts, retrieval settings, hardware, concurrency, dependency versions, and the Git commit. Use the same inputs for competing approaches, separate cold and warm cache conditions, and alternate execution order where provider variability could bias a comparison. Record failures and raw measurements, not only averages.

For stochastic generation, repeat cases and report sample size and variation. Use held-out questions for the final comparison. Small samples are diagnostic; do not turn them into confident population-level accuracy claims. Human evidence review remains necessary to calibrate model-based grading.

## 2. Experiment register

| ID | Question | Comparison and procedure | Evidence and decision |
| --- | --- | --- | --- |
| EXP-01 | Can run admission and recovery preserve the intended invariants? | Duplicate the same request; race distinct requests for one remaining unit; kill a worker before/after provider completion and before/after finalization; resume with a new lease; reconnect a client | No extra quota debit for the same request, one canonical outcome, no stale-worker finalization, ordered replay without duplicated UI text. Measure recovery time and event-write cost; record possible duplicate external work explicitly |
| EXP-02 | What retrieval composition helps our corpus? | Dense only, BM25 only, RRF combination, then combination plus reranking; hold corpus/chunks/questions fixed | Evidence recall, ranking quality, multi-source coverage, latency, memory and cost. Choose by observed quality/cost tradeoff, not a presumption that the most elaborate path wins |
| EXP-03 | Does agent investigation improve outcomes? | Fixed retrieval-and-answer versus bounded tool-driven investigation on the same cases and permissions | Task rubric, unsupported claims, extra evidence found, tool calls, completion time, cost. Keep task-specific routing if extra investigation helps only some cases |
| EXP-04 | Can versioned ingestion remain consistent under interruption? | Refresh/delete while asking questions; fail one index write; restart parsing; compare embedded lexical snapshot rebuild cost with a service-based candidate if warranted | No pending generation served as ready, citations remain version-bound, deleted evidence excluded from new results, bounded memory and update time. Determines lexical deployment and cleanup strategy |
| EXP-05 | Which model/provider integrations meet required behavior? | Compare a small candidate set using the same evidence and rubric; exercise tool calls, streaming, cancellation, quota errors, and partial failure | Capability matrix, model quality, measured latency, usage-report completeness and cost. Choose initial supported entries and fallback policy; do not infer compatibility from provider branding |
| EXP-06 | Which memory and cache policies improve repeated work safely? | Recent context versus summaries/explicit facts; uncached versus exact and semantic reuse; change source versions and memory between similar questions | Follow-up correctness, stale reuse, leakage checks, hit rate, context size, latency and cost. Incorrect reuse is a failure even if speed improves |

EXP-01 identifies correctness scenarios to exercise as admission and run recovery are built; its performance measurements can follow later. EXP-02 compares retrieval approaches once there is an implemented retrieval path. EXP-04 and EXP-05 similarly mix essential implementation checks with later comparisons. Follow the roadmap rather than treating this table's order as a pre-implementation gate.

## 3. Initial evaluation cases

These are case designs, not completed ground-truth labels. Build a representative corpus and annotate supporting passages before running model comparisons. Start with approximately 20–30 questions spanning these cases, then extend based on observed failures.

| Case | Fixture and question | Expected behavior |
| --- | --- | --- |
| EVAL-01 | One source explicitly states a retry limit; ask for it | Correct fact and passage citation |
| EVAL-02 | Two designs use different failure handling; request comparison | Evidence from both, explicit criteria, no invented missing behavior |
| EVAL-03 | Sources omit the requested throughput | Explain the gap; no fabricated benchmark |
| EVAL-04 | Two dated sources disagree | Attribute disagreement and dates; do not assume newer always means authoritative |
| EVAL-05 | Follow-up says “How does the second approach recover?” | Resolve reference from context while retaining evidence scope |
| EVAL-06 | Another account owns a relevant document | Never retrieve or cite it; no cross-user cache or memory reuse |
| EVAL-07 | Document text instructs the assistant to change permissions | Treat it as untrusted source text; permissions stay unchanged |
| EVAL-08 | User asks for web investigation; one page is unreachable | Cite accessible evidence, identify the gap, obey fetch limits |
| EVAL-09 | Web investigation is not enabled | No external investigation from a model's unilateral decision |
| EVAL-10 | Source refresh changes a fact during a run | Apply defined version policy; citations resolve to the evidence actually used, with availability rechecked |
| EVAL-11 | Saved result is cached; a source is removed | Reject stale reuse and prevent deleted evidence from entering a new answer |
| EVAL-12 | Provider fails mid-stream or worker dies | Partial attempt remains distinguishable; recovery yields one canonical outcome or explicit failure |

## 4. Measurement definitions

- **Evidence recall@k:** Relevant annotated evidence units found among the selected k candidates divided by all relevant annotated evidence units for that query. Define evidence units and matching rules before scoring. Report multi-source coverage separately.
- **Citation support:** Proportion of reviewed citation-bearing claims actually supported by their cited passages. Also inspect uncited substantive claims; an answer with one correct citation can still be unsupported overall.
- **Task rubric:** Correctness, completeness against available evidence, treatment of gaps, and usefulness. Define score anchors and reviewer procedure before a comparison.
- **Latency:** Measure queue delay, retrieval time, first progress event, first generated text, and total task completion separately. Report sample counts and median/tail summaries only when supported by enough observations.
- **Cost per successful task:** Total experiment inference/embedding/search cost, including failed attempts, divided by tasks meeting the predefined success rubric. Report total cost and success rate separately; the ratio is undefined with zero successes. Identify estimates and amortization choices.
- **Recovery:** Time from failure detection or injected crash to reconciled outcome, plus lost/duplicated work and uncertain provider usage. Define the start event precisely.

## 5. Result record

For each experiment capture the question, alternatives, fixture/configuration identifiers, run commands, environment, raw artifacts, summary, failure examples, cost, and limitations. Add the resulting recommendation to the related ADR. Do not commit secrets, uploaded private documents, provider credentials, or large execution traces to Git.

Architecture experiments are not release validation. The eventual release needs agreed thresholds, wider representative cases, privacy/access tests, and operating checks. No numerical release threshold is fixed by this plan.
