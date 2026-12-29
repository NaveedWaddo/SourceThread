# SourceThread — Progressive Delivery Roadmap

Date: 8 November 2026

Status: The Stage 4 conversation milestone is accepted through PR #19 and owner-reported manual UI verification. Stage 5 live delivery/cancellation are in open, unmerged PR #20. Model selection is implemented for review on the dependent `feat/model-selection` branch; the owner authorized commit/push and a dependent PR on 3 December. Both PRs must remain unmerged pending further authorization. See the [Stage 5 tracker](stages/05-product-capabilities.md); token streaming remains deferred.

Related: [PRD](../product/prd.md) · [Journeys](../product/user-journeys.md) · [Architecture](../design/architecture.md) · [Task template](task-template.md) · [Stage 1 tasks](stages/01-foundation.md)

## 1. How we will build

**Product outcome → stage → capability → small task → implementation → verification → review and commit → next task.**

We will not implement the whole product in one pass. Before starting a stage, clarify its outcome, dependencies, and relevant design decisions, then divide its capabilities into ordered tasks. Before starting a task, describe its approach, meaningful alternatives, scope, and completion checks. Implement and verify one task at a time so the owner can understand the decisions and learn from failures.

Keep later stages at capability level until their details become useful. Task plans can change as implementation reveals new information. Do not manufacture a detailed backlog months ahead or silently omit a planned capability.

The full feature ambition remains. The first working conversation is an internal milestone, not the complete release or an instruction to launch publicly.

## 2. Seven stages

| Stage | Outcome | Main capabilities to break into tasks | Exit evidence |
| --- | --- | --- | --- |
| 1. Implementation foundation | A reproducible local development and verification path | Repository/toolchain choices, frontend/backend skeleton, configuration, local dependencies, migration setup, frontend/API connection, local checks and developer instructions | Start from the documented setup, run the UI/API and dependency checks, exercise a migration, and run the local verification commands |
| 2. Accounts and private collections | Users can organize knowledge privately | Identity integration, internal user mapping, collection management, ownership enforcement, access/error states | Two test users manage their own collections; cross-user access is denied |
| 3. Source ingestion | Supported sources become usable knowledge | Initial formats/limits, file and URL intake, durable processing, extraction/chunking, indexing, source versions, status, retry, refresh and deletion | A supported source becomes searchable; failed or interrupted processing has a defined outcome; unfinished versions and other users' sources are excluded |
| 4. First complete conversation | One complete source-to-cited-answer path works | Run admission and daily allowance, LangGraph workflow, authorized retrieval, one provider/model, streaming, evidence references, saved history and follow-ups | Add sources, submit a question, verify its citations, reopen history and ask a follow-up; check access, allowance, duplicate requests and failure behavior |
| 5. Full planned capabilities | Broader product journeys work together | Additional model adapters, routing/fallback, richer retrieval, bounded web investigation, reports, controlled memory, cache strategies, cancellation and durable recovery | Each selected capability has its own acceptance evidence, and the full journeys work without breaking privacy, source integrity, or accounting |
| 6. Evaluation and improvement | Decisions and improvements are supported by measurements | Retrieval/model comparisons, fixed versus agent-directed workflows, memory/cache comparisons, load tests, latency/cost analysis, targeted optimization | Reproducible results, inspected failure cases, documented limitations, updated decisions and regression checks for changes |
| 7. Release preparation | The agreed product is ready for public use | Hosting, environments, secrets, deployment pipeline, monitoring, backups/restoration, operating/spend limits, release checks and runbooks | Agreed scope and release checks pass; deployment and recovery are demonstrated; production verification is recorded |

Dependencies normally follow stage order. Necessary foundations may cross boundaries: durable ingestion work begins in Stage 3; run identity and basic recovery semantics belong in Stage 4; Stage 5 extends recovery across advanced workflows. Do not postpone correctness until a later stage merely because its title mentions recovery or evaluation.

Deployment constraints should inform early design, even though hosted release work is concentrated in Stage 7. No cloud resources are authorized or provisioned by this roadmap.

## 3. Testing now, comparative benchmarking later

The owner has chosen implementation first, followed by comparative experiments once there is something meaningful to measure.

- During each task, check its intended behavior and relevant failure cases. Permissions, quota correctness, evidence provenance, source lifecycle, and persistence are implementation responsibilities.
- Add useful run identifiers, basic timings, usage records, and outcome information as their paths are built. Instrumentation is not a separate optimization project.
- Use a few representative examples to verify an implemented AI behavior. Do not require a full benchmark suite before building its first version.
- Stage 6 is the main home for systematic comparisons, performance benchmarking, and latency/cost optimization. A relevant comparison can happen earlier once a working path exists, but it is not a blanket prerequisite for implementation.
- If implementation uncovers a genuine feasibility blocker, investigate the smallest question needed to continue. Do not create competing implementations merely to satisfy an earlier experiment document.

The [experiment register](../quality/architecture-experiments.md) remains a backlog of questions and measurement methods, not an implementation gate. Its correctness scenarios also inform tests when the corresponding functionality is built.

## 4. Per-task working loop

1. **Understand:** Read relevant requirements, current code, dependencies, and previous findings. State the observable outcome.
2. **Explain and plan:** Break the work down if it is still too large. Explain meaningful options, recommend a path, and identify failure cases and checks. Resolve material unanswered product questions before dependent work.
3. **Implement:** Work on the current task's scope. Keep incidental improvements in the backlog rather than expanding the task without explanation.
4. **Verify:** Run the relevant checks and inspect the actual behavior. If a check fails, diagnose it, make the bounded correction, and verify again.
5. **Review and record:** Review the diff, update affected documentation, capture evidence and a short learning note, and suggest a focused commit using the [Git workflow](git-workflow.md). Leave changes unstaged and uncommitted until the owner commits or explicitly asks the agent to do so.
6. **Progress:** Mark the task done only when its completion conditions are met. Identify the next dependency-ready task and adjust the plan if findings require it.

Explain and recommend rather than silently following the first suggested implementation. Routine reversible decisions do not require a new approval round. The one-task-at-a-time approach is a learning and scope discipline, not a requirement to ask permission before every command or minor correction.

Keep one implementation task in progress at a time by default. A task should be small enough to review and explain as one coherent change. If it spans unrelated behaviors or cannot be verified independently, split it further. A commit need not correspond mechanically to every checklist item; related implementation and its tests belong together.

## 5. Planning, progress, and completion

Repository stage files under `docs/delivery/stages/` are the authoritative task/status records for now. Do not create a second conflicting tracker in GitHub issues unless we explicitly move tracking there or define a synchronization rule.

Task states:

- **Planned:** Outcome identified; decisions or dependencies may still need work.
- **Ready:** Dependencies and task scope are clear enough to implement and verify.
- **In progress:** Actively being implemented; default limit is one.
- **Awaiting review:** Implementation and relevant checks are complete; owner review and commit remain pending. Do not start another implementation task by default.
- **Blocked:** Cannot proceed without a named dependency, decision, or external change; record what can resolve it.
- **Done:** Completion evidence is recorded, relevant checks pass, changes are reviewed, and the result is committed.
- **Deferred:** Deliberately rescheduled with a reason and destination; not counted as completed or silently removed.

Stages progress from Planned to In progress to Complete. Stage completion requires its exit evidence and relevant tasks, not simply an empty checklist. A delivered planning document does not mean an implementation task is complete. Avoid percentage estimates based on incomparable task counts.

For routine tasks, a short stage entry with the outcome, check result, and any open item is sufficient. Use the [task template](task-template.md) when more detail helps. Include the task ID in the commit body for Git history.

## 6. Current progress and next action

Completed preparation: product brief, high-level PRD, user journeys, proposed architecture, initial ADRs, experiment backlog, and Git conventions. S1-01 completed the accepted foundation design and ADR-004 on 9 November 2026. S1-02 now supplies separately runnable web/API skeletons, dependency locks, configuration validation, request diagnostics, and local verification.

Accounts and private collections merged in PR #8. CI/CD is deferred to Stage 7. Stage 4 is integrated; Stage 5 is in progress and Stages 6–7 remain planned.

Next, review the saved-report draft against PR #24 and finish the Unicode and delete-button UI checks. Controlled memory is proposed for planning next. S5-04b web investigation is deferred until a concrete user task needs external/current evidence. Longer report generation, routing/fallback and caching remain later increments. See the [Stage 5 tracker](stages/05-product-capabilities.md) for checks and publication dependencies.
