# Git workflow

Date: 8 November 2026

## Purpose

Keep a readable history of product decisions, experiments, and implementation. A commit should explain one coherent change and remain understandable without the chat transcript.

## Working practice

1. Inspect status, current branch, recent history, and repository instructions before changes. Preserve unrelated edits and never stage the whole tree without reviewing what it contains.
2. After the initial documentation baseline, use a short-lived topic branch such as `docs/architecture`, `feat/source-ingestion`, or `experiment/hybrid-retrieval`. Avoid creating branches for every trivial edit.
3. Keep each commit focused. Separate an experiment's findings from adopting its implementation when that makes review clearer. Keep a required implementation and its tests together.
4. Inspect the diff and run checks relevant to the change. Documentation checks include local links, requirement references, whitespace, and diagram syntax where a renderer is available.
5. Leave changes unstaged and uncommitted for the owner's review unless they explicitly authorize staging/committing. Present a summary, verification evidence, suggested paths, and a commit message. The owner can commit themselves or ask the agent to commit after review. When authorized, stage explicit paths or selected hunks, then inspect the staged diff before committing.
6. When remote publication is part of the task, fetch and inspect remote changes before pushing the topic branch, then use a pull request for review and checks. Local commits and remote publication are distinct actions; do not report a push that has not occurred.
7. Merge only a reviewed coherent result. Use squash merge for exploratory WIP commits; preserve a small well-structured commit series when its steps aid understanding. Do not squash unrelated decisions into one giant change.

Conventional-style prefixes are a readability convention, not a requirement to install release tooling. Useful types include `docs`, `feat`, `fix`, `test`, `refactor`, and `chore`. Describe the resulting behavior, not “updates” or “changes.”

## Remote publication sequence

Recommend the next Git action at task handoff, but execute commits, pushes, PR creation, or merges only when the owner authorizes those actions. The normal sequence is:

1. **Review and commit locally.** Inspect new and modified files, run relevant checks, and commit explicit reviewed paths. This creates local history; it does not update GitHub.
2. **Fetch and inspect.** Before publication, run `git fetch origin`, confirm the remote default branch and PR base, and inspect the commits/diff that will be included. Do not overwrite another contributor's changes or force-push.
3. **Push the topic branch.** For the current branch, the owner can run `git push -u origin feat/foundation-scaffold` after committing and inspecting remote state. Later commits use `git push`. This updates the feature branch on GitHub; it does not merge into the default branch or deploy a product.
4. **Open a pull request.** Include the problem/outcome, scope, check results, and any pending manual checks. Mark it draft while review is incomplete. Even a solo developer benefits from this persistent review record. Creating the PR does not itself configure CI.
5. **Review and merge.** Inspect the PR's actual file/commit list, resolve findings, and check any configured CI. Do not claim CI passed before an observed run; it is not configured in S1-02. Merge only when the result is ready. Preserve a small useful commit series; squash noisy WIP history when appropriate.
6. **Begin the next task from the updated base.** After the working tree is clean, update the local default branch with a fast-forward pull and create the next topic branch. Do not merge automatically merely to start another task.

The owner authorized repository alignment on 9 November 2026. `main` is now published and configured as GitHub's default branch. The documentation branch was published through S1-01 and integrated via [PR #1](https://github.com/NaveedWaddo/SourceThread/pull/1). The owner committed/pushed S1-02 as `3fe4fc1`; [PR #2](https://github.com/NaveedWaddo/SourceThread/pull/2) records scaffold integration and this documentation correction. GitHub records the actual merge state; use merge commits to retain the existing meaningful history.

After integration, new work branches from updated `main`. S1-03 will use a fresh topic branch for planning; no database implementation is implied by creating it. Old topic branches may be retained until deliberately cleaned up. No hosted CI run is claimed: CI is still planned for S1-05. This one-time authorization does not remove the review-before-commit rule for future implementation tasks.

## History and repository hygiene

- Do not rewrite or force-push published history without an explicit reason and authorization. Prefer a corrective commit or revert.
- Keep code, contracts, migrations, and their relevant documentation consistent in the same logical change.
- Record architecture rationale in ADRs, then link the decision from implementation work where useful.
- Track dependency lockfiles when their toolchain is introduced. Pin runtime dependencies during implementation rather than claiming versions from design documents are tested.
- Commit small public/synthetic evaluation fixtures and configuration. Keep private uploads, credentials, local databases, caches, large model files, and raw traces out of the repository.
- Keep `.env.example` limited to placeholders. An ignore rule does not remove an already committed secret.
- Use release tags when there is an actual tested release; the current documentation baseline is not a product release.

## Current status and next automation

The initial commit captures the brief, PRD, journeys, and engineering instructions. Architecture and foundation design are recorded separately. S1-02 is committed and locally verified, with owner-authorized PR integration; see the authoritative [Stage 1 record](stages/01-foundation.md). Nothing has been deployed.

Introduce CI checks with the toolchain and a small useful implementation. Repository branch protection, automated checks, and pull-request rules are not configured merely because this workflow describes them. Choose those settings when the remote workflow is established.
