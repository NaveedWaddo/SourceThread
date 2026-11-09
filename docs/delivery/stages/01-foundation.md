# Stage 1 — Implementation Foundation

Stage status: Planned

Date: 8 November 2026

Related: [Roadmap](../roadmap.md) · [Architecture](../../design/architecture.md) · [Git workflow](../git-workflow.md)

## 1. Outcome and boundaries

Establish a reproducible local development path with frontend, backend, required local dependencies, migration setup, and useful verification. A small UI-to-API interaction must demonstrate that the foundation works.

This stage does not implement signup, collections, document ingestion, model inference, or the full orchestration engine. Those outcomes have their own stages. No provider credentials or cloud spending are needed merely to scaffold the application.

Proposed architecture choices remain proposals until the relevant task records a reasoned decision. Full benchmark comparisons are not required to choose a working implementation direction.

## 2. Ordered task register

| ID | Task | Depends on | Status |
| --- | --- | --- | --- |
| S1-01 | Define foundation layout, toolchain, and development contracts | Current product and architecture documents | Planned |
| S1-02 | Scaffold frontend and backend with configuration and basic health | S1-01 | Planned |
| S1-03 | Establish required local dependencies and migration lifecycle | S1-02 | Planned |
| S1-04 | Demonstrate a frontend-to-API interaction and failure state | S1-03 | Planned |
| S1-05 | Configure relevant automated checks and CI | S1-04 | Planned |
| S1-06 | Verify setup instructions and review the stage | S1-05 | Planned |

The dependency order is intentionally sequential for learning. Refine task steps before execution; split a task if its actual scope becomes too large.

## 3. S1-01 — Define the foundation

**Outcome:** A concise foundation design supplies enough decisions to scaffold without guessing.

**Review proposal:** [Detailed S1-01 plan](01-01-foundation-review-plan.md), prepared on 9 November 2026. The owner requested review and a subsequent instruction before implementation. Task status remains Planned; no toolchain or storage recommendation is accepted merely by drafting this proposal.

**Plan:**

1. Inspect the machine and repository tool availability; do not assume runtime versions or installed container tools.
2. Compare practical repository layouts and recommend one that keeps frontend/backend responsibilities clear without introducing a shared platform dependency.
3. Select dependency managers, runtime versions, and basic tooling using current compatibility information at implementation time.
4. Record configuration ownership, local service topology, startup/check commands, and a small health-response contract.
5. Resolve which database and migration tool the foundation will use; make any accepted ADR changes explicit. Define separate application and future checkpoint ownership without inventing product schemas yet.

**Completion checks:** The resulting design identifies paths, processes, ports/configuration, dependencies, health behavior, verification commands, and unresolved decisions. It contains no real secrets and no claim that the application exists.

**Learning focus:** Repository boundaries, configuration, reproducibility, migrations, and why development topology differs from production deployment.

**Evidence:** Preparatory read-only inventory and official documentation review are recorded in the linked proposal. Final design, decision acceptance, and implementation are pending owner review; this is not task completion.

## 4. S1-02 — Scaffold application processes

**Outcome:** The selected frontend and backend start locally with documented configuration.

**Plan:** Create the selected project structures and dependency lockfiles; add configuration validation and placeholder-only environment examples; implement an application liveness response; display an honest starter UI; record basic structured request identifiers without private content.

**Completion checks:** Both processes start using documented commands; backend liveness responds; missing required configuration produces a useful error; no provider call is needed to run the skeleton. Run the relevant build/static checks.

**Learning focus:** Process startup, dependency management, typed configuration, and liveness versus dependency readiness.

**Evidence:** Not started.

## 5. S1-03 — Local dependencies and migrations

**Outcome:** Selected dependencies can be started reproducibly, and database changes have a versioned execution path.

**Plan:** Add the local database setup and only the dependencies required by the foundation; define persistence and readiness checks; configure the migration tool and verify its lifecycle with a minimal justified schema or fixture. Do not create empty tables for the entire future product. Record how later Chroma, object storage, and worker needs will be introduced without claiming they already work.

**Completion checks:** A clean local database reaches the expected migration version; applying the current migrations again causes no unintended change; a stopped dependency produces a visible readiness failure. Document how data persists and how development reset differs from ordinary startup; do not delete existing user data to demonstrate reset.

**Learning focus:** Schema history, persistent volumes, dependency readiness, and safe local setup.

**Evidence:** Not started.

## 6. S1-04 — Connect UI and API

**Outcome:** The browser performs a small real API interaction and presents both success and failure clearly.

**Plan:** Implement the chosen routing/proxy arrangement, a typed response contract, and loading/success/error states. Use a development-oriented connection/status view, not a pretend chat product. Handle unavailable backend responses visibly.

**Completion checks:** The UI obtains the expected response; stopping the backend shows the intended error; restarting permits recovery. The interface exposes no secrets. Verify the path through the browser or an appropriate end-to-end check.

**Learning focus:** Browser/server boundaries, API contracts, error handling, and local request routing.

**Evidence:** Not started.

## 7. S1-05 — Automated checks and CI

**Outcome:** Contributors have consistent commands to verify changes, and the repository has a CI workflow expressing those checks.

**Plan:** Configure relevant formatting/lint/type/build checks and meaningful tests for behavior already implemented. Run them locally and add the corresponding CI configuration with dependency installation from lockfiles. Keep credentials and model APIs unnecessary for foundation checks.

**Completion checks:** Local checks pass; the workflow references real commands and required service setup. A successful hosted CI run can only be recorded once the branch is published and the run is observed. Until then, distinguish locally validated configuration from hosted execution.

**Learning focus:** Reproducible verification, what each check proves, and the difference between writing a workflow and observing it pass.

**Evidence:** Not started.

## 8. S1-06 — Reproduce and review

**Outcome:** The setup guide matches reality and the next stage can rely on the foundation.

**Plan:** Verify startup from a clean, non-destructive setup or isolated checkout/environment; run the local checks; inspect configuration and migration instructions; record limitations; review the diff/history and update the README. Then prepare the Stage 2 task breakdown using what we learned.

**Completion checks:** A documented start/verify/stop procedure works; the UI-to-API path and dependency failure behavior are demonstrated; completion evidence exists for preceding tasks. If remote publication has not happened, explicitly record hosted CI execution as pending rather than claiming it passed.

**Learning focus:** Developer experience, reproducibility, stage review, and adjusting the next plan using evidence.

**Evidence:** Not started.

## 9. Completion review

Complete this section after implementation. Record achieved exit evidence, remaining limitations, learning notes, and the next stage's ready task. No implementation task is complete merely because this breakdown exists.
