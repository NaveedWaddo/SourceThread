# Architecture decision register

An architecture decision record (ADR) preserves why a consequential choice was made. Proposed records are recommendations to validate, not settled requirements.

| ID | Decision | Status |
| --- | --- | --- |
| [ADR-001](0001-application-and-worker-boundaries.md) | Modular application with separate API and worker processes | Proposed |
| [ADR-002](0002-storage-responsibilities.md) | PostgreSQL authority, object storage, Chroma and separate lexical retrieval | Proposed |
| [ADR-003](0003-durable-runs-and-event-streaming.md) | Durable runs with independent event subscriptions | Proposed |

Use statuses Proposed, Accepted, Rejected, or Superseded. When accepting a record, add the date and supporting evidence. If a decision changes, link its successor and retain the old reasoning. Implementation experiments are not automatically production decisions.

For new records include context, alternatives, recommendation, consequences, evidence, and conditions for reconsideration. Link the relevant product requirement and experiment rather than copying the entire PRD.
