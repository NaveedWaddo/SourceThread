# ADR-003: Durable runs independent of browser stream connections

Date: 8 November 2026

Status: Proposed

## Context

Questions consume limited daily allowance. Investigations can make several remote calls, outlive a browser connection, and fail after producing partial output. REQ-009, REQ-013, and REQ-014 require understandable history, admission, interruption, and recovery.

## Alternatives

1. Run the graph inside a streaming request: easiest direct path, but disconnect and process failure semantics need extra handling and cannot be inferred from the HTTP stream.
2. Create a durable run and execute it in a worker; subscribe separately to its events: supports reconnect and recovery with explicit job and event machinery.
3. Adopt a separately hosted agent/durable-workflow platform: may provide scheduling and history infrastructure, but introduces another deployment and platform contract to evaluate.

For event delivery, consider SSE plus ordinary HTTP commands or a WebSocket connection. Text chat needs server-to-client updates; bidirectional socket messaging is not currently a product requirement.

## Recommendation

Choose option 2 with SSE event subscriptions. Admission atomically reserves quota and records the run plus durable work. Workers execute the graph and persist ordered event batches, attempt outcomes, and final product records. The stream serves committed events and supports cursor-based replay within a defined retention window.

Start the durable-work implementation with PostgreSQL-backed work and leases, considering a maintained library before writing queue infrastructure. A broker/framework remains a valid alternative. This mechanism schedules graph execution; it does not replace LangGraph's state transitions and checkpoints. Verify correctness during implementation and compare performance after a runnable path exists, following the delivery roadmap.

Use user-scoped idempotency keys, bounded retry policies, worker leases and fencing, explicit cancellation, and reconciliation. Do not claim exactly-once inference or that a checkpoint and product result commit atomically.

## Consequences

Durable event writes add latency and storage overhead. Batch output and measure it. The browser must distinguish provisional output from canonical completion, and each new attempt from a continuation. An expired replay cursor requires a canonical snapshot. Usage can need reconciliation after provider failures.

Exact failure refunds, reset timezone, cancellation accounting, retention, and the daily limit are product policies still to resolve. The architecture must support them without inventing a policy through accident of implementation.

## Evidence and next check

[EXP-01](../quality/architecture-experiments.md) must demonstrate duplicate admission, last-unit concurrency, crash recovery, fencing, and replay. [EXP-05](../quality/architecture-experiments.md) examines real-provider differences after access and spend bounds are defined. This record is a proposal, not a claim of verified durability.

## Reconsider when

Event persistence overhead is disproportionate, a hosted platform meets our learning and ownership needs more effectively, a broker is justified by workload, or the product gains actual bidirectional real-time requirements.
