# Phase 3.5 Acceptance Tests: Memory Substrate (Planning)

This doc defines the minimum acceptance tests for the memory substrate.

## Contract + Example Validation

Acceptance:
- Schemas exist under `contracts/schema/`:
  - `memory-item.v1.schema.json`
  - `memory-upsert.v1.schema.json`
  - `memory-query.v1.schema.json`
  - `memory-query-result.v1.schema.json`
  - `memory-error.v1.schema.json`
  - `memory-delete.v1.schema.json`
  - `memory-replication-policy.v1.schema.json`
  - `memory-ingest.v1.schema.json`
  - `memory-ingest-result.v1.schema.json`
  - `memory-merge-plan.v1.schema.json`
  - `memory-feedback.v1.schema.json`
  - `memory-ingestion-policy.v1.schema.json`
  - `memory-consolidation-policy.v1.schema.json`
  - `memory-consolidate.v1.schema.json`
  - `memory-consolidate-result.v1.schema.json`

- Example payloads exist under `contracts/examples/`:
  - `memory-item.v1.example.json`
  - `memory-upsert.v1.example.json`
  - `memory-query.v1.example.json`
  - `memory-query-result.v1.example.json`
  - `memory-error.v1.example.json`
  - `memory-query-result.error.v1.example.json`
  - `memory-query-result.global.v1.example.json`
  - `memory-delete.v1.example.json`
  - `memory-replication-policy.v1.example.json`
  - `memory-ingest.v1.example.json`
  - `memory-ingest-result.v1.example.json`
  - `memory-merge-plan.v1.example.json`
  - `memory-feedback.v1.example.json`
  - `memory-ingestion-policy.v1.example.json`
  - `memory-consolidation-policy.v1.example.json`
  - `memory-consolidate.v1.example.json`
  - `memory-consolidate-result.v1.example.json`

- Optional (envelope wrappers):
  - `contracts/examples/control-plane/memory.*.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/mesh.capability.advertise.memory-provider.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.delete.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.query.result.global.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.replication.policy.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.ingest.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.ingest.result.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.merge.plan.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.feedback.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.ingestion.policy.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.consolidation.policy.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.consolidate.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.consolidate.result.event-envelope.v1.sample.json`

## Tier 1 (Hive) Behavior

Write semantics:
- Upsert creates a memory item at (scope, namespace, key).
- A second upsert replaces the value and updates timestamps deterministically.

Query semantics:
- Exact key lookup returns the latest value.
- Unknown key returns empty.

Durability:
- When durability is enabled, a restart does not lose committed memory items.

Idempotency:
- Replaying the same upsert (same message_id) does not duplicate state.

Safety:
- Oversize values are rejected (max size knob).
- Writes to forbidden namespaces/keys are rejected when policy is enabled.

Error handling:
- Query errors return a `MemoryQueryResult` with empty `items` and `error` set.
- Optional: a `memory.error.v1` side-channel EventEnvelope may be emitted.
