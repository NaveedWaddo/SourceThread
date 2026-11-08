# Git workflow

Date: 8 November 2026

## Purpose

Keep a readable history of product decisions, experiments, and implementation. A commit should explain one coherent change and remain understandable without the chat transcript.

## Working practice

1. Inspect status, current branch, recent history, and repository instructions before changes. Preserve unrelated edits and never stage the whole tree without reviewing what it contains.
2. After the initial documentation baseline, use a short-lived topic branch such as `docs/architecture`, `feat/source-ingestion`, or `experiment/hybrid-retrieval`. Avoid creating branches for every trivial edit.
3. Keep each commit focused. Separate an experiment's findings from adopting its implementation when that makes review clearer. Keep a required implementation and its tests together.
4. Inspect the diff and run checks relevant to the change. Documentation checks include local links, requirement references, whitespace, and diagram syntax where a renderer is available.
5. Stage explicit paths or selected hunks. Use a descriptive message, for example `docs(architecture): define durable investigation boundaries` or `feat(knowledge): expose source processing status`.
6. When remote publication is part of the task, fetch and inspect remote changes before pushing the topic branch, then use a pull request for review and checks. Local commits and remote publication are distinct actions; do not report a push that has not occurred.
7. Merge only a reviewed coherent result. Use squash merge for exploratory WIP commits; preserve a small well-structured commit series when its steps aid understanding. Do not squash unrelated decisions into one giant change.

Conventional-style prefixes are a readability convention, not a requirement to install release tooling. Useful types include `docs`, `feat`, `fix`, `test`, `refactor`, and `chore`. Describe the resulting behavior, not “updates” or “changes.”

## History and repository hygiene

- Do not rewrite or force-push published history without an explicit reason and authorization. Prefer a corrective commit or revert.
- Keep code, contracts, migrations, and their relevant documentation consistent in the same logical change.
- Record architecture rationale in ADRs, then link the decision from implementation work where useful.
- Track dependency lockfiles when their toolchain is introduced. Pin runtime dependencies during implementation rather than claiming versions from design documents are tested.
- Commit small public/synthetic evaluation fixtures and configuration. Keep private uploads, credentials, local databases, caches, large model files, and raw traces out of the repository.
- Keep `.env.example` limited to placeholders. An ignore rule does not remove an already committed secret.
- Use release tags when there is an actual tested release; the current documentation baseline is not a product release.

## Current status and next automation

The initial local commit captures the existing brief, PRD, journeys, and engineering instructions. Architecture work is recorded separately. These are documentation changes; no runtime tests or deployed behavior are implied.

Introduce CI checks with the toolchain and a small useful implementation. Repository branch protection, automated checks, and pull-request rules are not configured merely because this workflow describes them. Choose those settings when the remote workflow is established.
