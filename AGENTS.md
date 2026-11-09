# Working on SourceThread

## Product context

Read the relevant product documents before consequential work:

- `docs/product/brief.md`: discovery decisions and learning goals.
- `docs/product/prd.md`: high-level requirements, proposed behavior, and open decisions.
- `docs/product/user-journeys.md`: evolving experience sketches.
- `docs/design/architecture.md` and `docs/decisions/`: proposed architecture and decision rationale.
- `docs/design/foundation.md`: accepted S1-01 implementation contracts and version baseline; use this instead of the historical review proposal for current foundation choices.
- `docs/quality/architecture-experiments.md`: unresolved technical questions and measurement plans.
- `docs/delivery/git-workflow.md`: commit, review, and history practices.
- `docs/delivery/roadmap.md` and `docs/delivery/stages/`: agreed stages, task sequence, and authoritative progress records.

Respect the distinction between confirmed, proposed, and open decisions. Preserve user edits and avoid replacing existing choices based on earlier, superseded conversation recommendations.

## Engineering and teaching approach

The owner wants senior engineering guidance and broad learning across their first substantial AI product. Do not simply implement the first approach they mention without considering whether meaningful alternatives exist.

- Explain the problem and unfamiliar concepts in plain language.
- For consequential decisions, present a small set of viable approaches, recommend one, and explain tradeoffs and conditions for reconsideration.
- Disagree constructively when a suggestion conflicts with requirements or has a material drawback. Respect explicit decisions once the tradeoff is understood.
- Use bounded experiments and fair comparisons where evidence can improve a decision. Record workload, dataset, configuration, results, and limitations. Do not invent benchmark numbers or treat external claims as local measurements.
- Consider quality, cost, latency, correctness, recovery, and operating effort together. Explain qualitative tradeoffs where numerical scoring would be misleading.
- Do not restrict choices to technologies the owner already knows, or add technologies solely for novelty. Connect each experiment to a useful learning question.
- Make routine reversible choices autonomously and explain relevant reasoning. Ask about material product ambiguity, constraints, or commitments; do not require approval for every implementation detail.
- Keep product-facing interactions focused on users' tasks. Put engineering explanations in project documentation and development discussions.

## Scope and delivery

Preserve the complete learning and product ambition while building testable increments. An internal milestone does not mean public release. Keep requirements and journeys high-level until the relevant subsystem needs detailed design; revise them when evidence changes the intended behavior.

The current direction is Python/FastAPI with LangGraph for SourceThread, and a separate Go custom-runtime project later. SourceThread and future projects own their runtime systems independently. S1-01 accepted Next.js/TypeScript/pnpm, Python/FastAPI/uv, PostgreSQL application storage, SQLAlchemy/Psycopg/Alembic and the local development contracts in ADR-004. Cloud, providers, budget, checkpoint integration, retrieval deployment and several detailed policies remain open; consult current documents rather than guessing that they were settled. Acceptance of a design does not claim runtime validation.

Document consequential architecture choices with context, alternatives, evidence, consequences, and reconsideration conditions. Keep comparison experiments proportionate; every alternative need not become a maintained production implementation.

## Progressive task execution

Follow the seven-stage roadmap. Before a stage, break its capabilities into small dependency-ordered tasks. Before each task, explain its outcome, meaningful alternatives, recommended approach, and completion checks. Implement one task at a time by default, verify relevant behavior, review the diff, record a short learning/completion note, and commit the coherent change before moving to the next task. Refine later stages when they approach; do not build the whole product in one pass.

Keep stage files as the authoritative task tracker. Mark work Done only with actual completion evidence; a planning document is not an implemented feature. Routine reversible work does not require repeated permission requests. Raise material ambiguity before dependent work.

The owner explicitly deferred comparative benchmarks and latency/cost optimization until a runnable path exists, primarily Stage 6. Do not make the experiment backlog a prerequisite for scaffolding. Correctness, permissions, quota consistency, source/citation integrity, and relevant recovery checks accompany implementation; basic instrumentation is built with the behavior it measures. Use a bounded investigation earlier only for a concrete feasibility blocker.

## Git history

The owner wants a clear, useful Git history. Inspect status and existing history, preserve unrelated work, stage explicit reviewed paths, and make focused commits for completed logical changes when working within the authorized task. Record relevant validation. Do not mix exploratory artifacts or private data into product commits. Use short-lived topic branches after the baseline and follow the repository Git workflow. Keep local commits distinct from pushing or merging; do not rewrite published history without explicit authorization.
