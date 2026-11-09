# Delivery task template

Use this template for task details inside the relevant stage file. The stage's task register is the authoritative status list. Keep entries proportionate to the task; a small task does not need an essay.

## Sx-yy — Observable task outcome

**References:** Requirement IDs, journey, design/ADR, and dependency task IDs.

**Outcome:** What will a user or developer be able to observe when this task is done?

**Scope:** Included work and clear boundaries. Record related improvements as later tasks instead of silently expanding scope.

**Approach and learning:** Explain the relevant concept, viable alternatives where consequential, recommended approach, and tradeoffs. Say what remains uncertain. Comparative measurements are deferred until there is a runnable subject unless a concrete blocker requires a bounded investigation.

**Steps:** List small ordered implementation steps. If they are independently substantial outcomes, split them into separate tasks.

**Completion checks:** Observable success and relevant failure behavior. Include access, retries, empty states, or concurrency only where relevant to this task. State how to check them.

**Dependencies and open decisions:** Name what must be resolved before dependent work. Do not assume an unresolved product policy has been approved.

**Completion record:**

- Implemented behavior and meaningful differences from the plan.
- Verification commands or manual procedure and results.
- Remaining limitations or follow-up tasks.
- Short learning note: a decision, failure, or discovery and its consequence.
- Git trace: use this task ID in the implementation commit body; optionally link a later PR or existing commit from a subsequent update.

Use Awaiting review after implementation and verification while owner review/commit is pending. When the owner authorizes the commit, include the Done status/evidence update in that commit; do not report completion if the commit fails. Do not populate completion evidence in advance or stage/commit without explicit authorization.
