# Phase 3.5: Memory Substrate (Planning)

This phase introduces contextual + shared memory as a first-class subsystem.

Position in roadmap:
- after Phase 3 Hive reliability (outbox/ack/dedupe)
- before Phase 4 Mesh discovery (optional)

Rationale:
- The outbox/replay machinery enables a reliable durable memory log.
- Mesh/Swarm benefit from a stable shared state store.

## Objectives

- Define and validate memory contracts (payload schemas).
- Provide a hive-level durable memory provider (Tier 1).
- Provide minimal APIs for upsert/query.

## Deliverables

- Planning:
  - `docs/planning/MEMORY_LAYER.md`
  - `docs/planning/OPEN_QUESTIONS_MEMORY.md`

- Contracts (payload-level):
  - `contracts/schema/memory-item.v1.schema.json`
  - `contracts/schema/memory-upsert.v1.schema.json`
  - `contracts/schema/memory-query.v1.schema.json`
  - `contracts/schema/memory-query-result.v1.schema.json`
  - `contracts/schema/memory-error.v1.schema.json`
  - `contracts/schema/memory-delete.v1.schema.json`

- Examples:
  - `contracts/examples/memory-upsert.v1.example.json`
  - `contracts/examples/memory-query.v1.example.json`
  - `contracts/examples/memory-query-result.v1.example.json`
  - `contracts/examples/control-plane/memory.*.event-envelope.v1.sample.json`
  - `contracts/examples/memory-query-result.global.v1.example.json` (optional Tier 2)

## Acceptance

- Memory contracts exist and examples validate.
- Tier 1 (hive) memory writes are durable when enabled.
- Query returns stable, deterministic results for exact key lookups.

## Dependencies

- Uses Phase 3 outbox primitives for durability and replay.
- Uses universal envelope conventions for transport.
