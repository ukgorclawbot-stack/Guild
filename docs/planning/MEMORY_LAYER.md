# Contextual + Shared Memory Layer (Draft)

This document plans a contextual memory and shared memory layer for AAS.

The memory layer is a control-plane service that provides:
- contextual recall for agents and orchestrations
- a shared, queryable blackboard across plugins/hives

It complements:
- `docs/planning/COMM_NETWORK.md`
- `docs/planning/HIVE_SWARM_MESH_SPEC.md`
- `docs/planning/CAPABILITY_ID_AND_ROUTING.md`

## Goals

- Provide a stable API for reading/writing "memory" that is transport-agnostic.
- Support multiple scopes:
  - per-session (agent local context)
  - per-task (handoff/work item context)
  - per-hive (shared memory within a fault domain)
  - global (shared across the swarm; best-effort)
- Make writes durable when required (via outbox/event sourcing).
- Preserve identity and traceability (message_id/trace_id) for memory operations.

## Non-goals (MVP)

- Building a full vector search platform.
- Hard real-time consistency across machines.
- Automatic "memory" without an explicit write policy.

## Definitions

Contextual memory:
- short-lived, session/task scoped recall to reduce repeated discovery

Shared memory:
- a shared blackboard for facts, state, and decisions that multiple components
  can read/write

Memory item:
- an addressable unit stored in the memory layer

## Memory Tiers (Planned)

Tier 0 - Local Context Buffer (ephemeral)
- owned by agent runtime
- TTL in seconds/minutes
- safe to drop

Tier 1 - Hive Shared Memory (durable)
- owned by hive (fault domain)
- event-sourced (append log) with a read model
- durable truth for hive-level shared state

Tier 2 - Swarm Shared Memory (best-effort)
- derived from hive memories
- uses mesh/swarm overlays to discover providers
- consistency is eventual and may be partial

Rule:
- correctness-critical state should be Tier 1.

## Addressing and Scoping

All memory operations carry:
- `scope`:
  - `session:{session_id}`
  - `task:{task_id}`
  - `hive:{hive_id}`
  - `global`
- `namespace` (string): e.g. `decisions`, `capabilities`, `observations`
- `key` (string): stable identifier within namespace

Recommended key patterns:
- `decision/{id}`
- `capability/{capabilityId}`
- `entity/{type}/{id}`

## Data Model (MVP)

Memory item fields (conceptual):
- `key`: (scope, namespace, key)
- `value`: JSON object
- `tags`: string[]
- `createdUtc`, `updatedUtc`
- `ttlSec` (optional)
- `source`: provider identity (hiveId/instanceId/componentId)
- `traceId` (optional)

Write semantics:
- `upsert`: replace value for key
- `patch`: merge/update (optional)
- `append`: add an event to an append-only stream (optional)

## Contracts (Proposed)

Payload schemas to add under `contracts/schema/`:
- `memory-item.v1.schema.json`
- `memory-upsert.v1.schema.json`
- `memory-query.v1.schema.json`
- `memory-query-result.v1.schema.json`
- `memory-error.v1.schema.json`
- `memory-delete.v1.schema.json`
- `memory-ingest.v1.schema.json`
- `memory-ingest-result.v1.schema.json`
- `memory-merge-plan.v1.schema.json`
- `memory-feedback.v1.schema.json`
- `memory-consolidation-policy.v1.schema.json`
- `memory-consolidate.v1.schema.json`
- `memory-consolidate-result.v1.schema.json`

Status:
- Draft schema files created under `contracts/schema/` with `$id`:
  - `https://aas.local/contracts/memory-item/v1`
  - `https://aas.local/contracts/memory-upsert/v1`
  - `https://aas.local/contracts/memory-query/v1`
  - `https://aas.local/contracts/memory-query-result/v1`
  - `https://aas.local/contracts/memory-error/v1`
  - `https://aas.local/contracts/memory-delete/v1`
  - `https://aas.local/contracts/memory-ingest/v1`
  - `https://aas.local/contracts/memory-ingest-result/v1`
  - `https://aas.local/contracts/memory-merge-plan/v1`
  - `https://aas.local/contracts/memory-feedback/v1`
  - `https://aas.local/contracts/memory-consolidation-policy/v1`
  - `https://aas.local/contracts/memory-consolidate/v1`
  - `https://aas.local/contracts/memory-consolidate-result/v1`

Envelope conventions (proposed):
- `kind`: `memory`
- `topic`:
  - `memory.upsert.v1`
  - `memory.query.v1`
  - `memory.query.result.v1`

NATS subject:
- Publish on `aas.events` (initially) and filter by `kind/topic`.

## Reliability

For Tier 1 (hive durable memory):
- memory writes must be recorded in the hive outbox
- NATS is an optional fast path for propagation

Idempotency:
- memory writes should be idempotent by `(scope, namespace, key, op)` or by
  message_id where feasible.

## Security / Safety

Hard rules:
- do not store secrets in shared memory
- tag and redact sensitive fields at write boundaries

Operational knobs (planned):
- disable global scope
- disable append streams
- enforce max item size

## Acceptance (Planning)

MVP acceptance criteria:
- A clear, versioned payload schema set exists.
- Hive memory can accept upserts and answer queries.
- Memory writes are durable when configured (outbox-backed).
- Router can locate a memory provider (local -> swarm -> mesh).
