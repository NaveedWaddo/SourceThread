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

Follow the seven-stage roadmap one small task at a time. For routine work, give a brief plan in chat with the intended change and how to verify it, then focus on implementation and checks. Reserve detailed written plans for explicit requests or decisions whose tradeoffs need a lasting record.

Record the result, checks, and any open item once in the stage tracker. Update the setup guide, PRD, or design record only when the change affects what that document describes. Keep routine engineering explanations in chat.

Keep stage files as the authoritative task tracker. Mark work Done only with actual completion evidence; a planning document is not an implemented feature. Routine reversible work does not require repeated permission requests. Raise material ambiguity before dependent work.

The owner explicitly deferred comparative benchmarks and latency/cost optimization until a runnable path exists, primarily Stage 6. Do not make the experiment backlog a prerequisite for scaffolding. Correctness, permissions, quota consistency, source/citation integrity, and relevant recovery checks accompany implementation; basic instrumentation is built with the behavior it measures. Use a bounded investigation earlier only for a concrete feasibility blocker.

## Verification and developer onboarding

Prefer scripted checks and concise output to conserve the owner's token budget. Do not launch browsers, perform visual inspection, or run browser automation unless the owner explicitly requests it. Give the owner a short manual checklist for UI behavior and record those checks as pending until they report results. Do not claim lint, type checks, builds, or API tests prove visual behavior.

Use the existing frontend and backend check entry points; rerun relevant failing checks after fixes and broader checks only when warranted. Preserve meaningful correctness/recovery tests. Run these commands locally during development. Revisit CI/CD when preparing the first production release. Keep the root README as the entry point, shared setup in `docs/development/local-development.md`, and concise component READMEs linking to it; avoid duplicating full installation instructions. Add working database setup instructions with S1-03.

## Git history and publication

The owner wants to review changes before committing (explicit instruction during S1-02). Inspect status and existing history, preserve unrelated work, and leave changes unstaged and uncommitted unless the owner asks otherwise. Suggest a commit message and exact paths after verification. The owner may commit personally or explicitly ask the agent to commit; ordinary implementation approval is not commit authorization. Record relevant validation. Do not mix exploratory artifacts or private data into product commits. Use short-lived topic branches after the baseline and follow the repository Git workflow. Keep local commits distinct from pushing or merging; do not rewrite published history without explicit authorization.

With each completed task, recommend whether to push the topic branch, open/update a PR, and merge, and explain any prerequisite. A suggestion is not execution authorization; do not push, create a PR, or merge merely because implementation was approved.
