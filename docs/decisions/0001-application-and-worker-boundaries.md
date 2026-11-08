# ADR-001: Modular application with separate API and worker processes

Date: 8 November 2026

Status: Proposed

## Context

SourceThread combines interactive chat, potentially expensive source ingestion, and investigations that need cancellation and recovery (REQ-003, REQ-009, REQ-014). The owner wants to understand the entire system, while the project must remain independent of future applications.

## Alternatives

1. Execute everything in the API process: direct flow and low deployment overhead, but parsing and investigation lifetime become coupled to request-serving processes.
2. One modular backend with separate API, run-worker, and ingestion-worker processes: common code and ownership, explicit durable work coordination, and independent concurrency limits.
3. Independent services for every subsystem: stronger deployment boundaries, but more contracts, network failures, and coordinated data operations.

## Recommendation

Choose option 2 as the working design. Use Python/FastAPI for the API and existing application direction of LangGraph for graph execution. Retrieval, providers, tools, and memory policies live behind ordinary module interfaces. The workers and API may share an application artifact while using different process entry points and restricted credentials.

This is not a custom graph runtime project. Job admission, leases, and reconciliation coordinate execution around LangGraph. Prefer established supporting libraries where suitable.

## Consequences

We must design durable job dispatch, cancellation, concurrency limits, and state ownership. We avoid requiring independent deployments for every code module. Background work can scale independently, but shared storage and code changes still need compatible migrations and deployment coordination.

## Evidence and next check

The product requirements justify separating work lifetimes; no performance claim has been measured. [EXP-01 and EXP-04](../quality/architecture-experiments.md) will test run recovery and ingestion pressure. [High-level architecture](../design/architecture.md) defines responsibilities.

## Reconsider when

A measured workload needs separate retrieval capacity; a subsystem has distinct ownership or stronger isolation needs; or operating the proposed worker boundary proves disproportionate to the actual workload. Extraction should address that evidence rather than follow a blanket microservices preference.
