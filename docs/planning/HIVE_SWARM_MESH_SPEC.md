# Hive / Swarm / Mesh Hybrid Spec (Draft)

This draft defines responsibilities and interfaces for the hybrid model.

It is intentionally macro-level. The goal is to avoid mixing concepts and to
make redundancy and discovery explicit.

## Definitions

- Hive: A fault domain. Owns reliability and local composition.
- Mesh: A discovery overlay. Answers "who can do X?".
- Swarm: Membership + redundancy decisions. Answers "who is primary?".

Capability addressing:
- `capabilityId = "{name}@{version}"`.
- See: `docs/planning/CAPABILITY_ID_AND_ROUTING.md`.

## Hive Responsibilities

Reliability (must have):
- durable outbox
- retry/backoff
- dedupe (receiver)
- ACK and delivery cursor (for `require_ack`)
- pruning/compaction

Composition (must have):
- local capability registry
- local health snapshot
- local event bus

Interfaces (must expose):
- heartbeat
- capability advertisement (to mesh)
- membership heartbeat (to swarm)

## Mesh Responsibilities

Mesh is best-effort:
- aggregates advertisements
- supports queries:
  - providers for capability
  - provider metadata
  - basic health signals

Mesh is NOT:
- a source of truth for delivery or correctness
- required for single-node operation

## Swarm Responsibilities

Swarm is about redundancy and deterministic selection:
- membership/liveness with TTL
- primary/secondary selection for a capability provider set
- failover rules

Swarm should expose:
- current membership state
- provider assignments

## Contracts Needed (Phase 4/5)

Proposed new schemas (names only; to be created under `contracts/schema/`):

- `mesh-capability-advertisement.v1.schema.json`
  - capability name/version
  - provider identity (hive id, instance id, component id)
  - transport hints (bus/nats/outbox/plugin)
  - contract refs (schema ids/paths)
  - cost/latency hints (best-effort)
  - locality/labels (best-effort)
  - ttl + emitted_utc

- `swarm-membership-heartbeat.v1.schema.json`
  - nodeId / instanceId
  - emittedUtc / ttlSec
  - health status
  - capability list

- `swarm-provider-assignment.v1.schema.json`

Status:
- Draft schema files created under `contracts/schema/`.
  - capabilityId
  - primary provider identity
  - secondaries
  - epoch + computedUtc

## MVP Implementation Plan (Phase 4/5)

### Phase 4 MVP: Mesh Directory

Goal:
- Best-effort directory: answer "who advertises capability X?".

Minimum behavior:
- Ingest advertisements from local hive(s) and optionally from NATS.
- Store in-memory map keyed by `capability_id -> providers[]`.
- Expire entries by TTL.
- Expose query surface (internal API first; HTTP later if needed).

Non-goals (MVP):
- No correctness dependencies (router must still operate locally without mesh).
- No distributed consensus.

Design details:
- `docs/planning/PHASE_4_MESH_DIRECTORY.md`

### Phase 5 MVP: Swarm Membership + Deterministic Failover

Goal:
- Deterministic selection of a primary provider for a capability set.

Minimum behavior:
- Each node emits membership heartbeats with TTL.
- A swarm coordinator computes assignments per capability.
- Router uses assignments when available; falls back to local or mesh.

Selection rule (placeholder):
- Stable sort by (health, weight, last_seen, provider_id) and pick first as primary.

Observability:
- Expose current membership + assignment epoch for debugging.

Design details:
- `docs/planning/PHASE_5_SWARM_MEMBERSHIP.md`

## Router Integration (Phase 4/5)

Selection should be layered:
1) Local provider (if available and healthy)
2) Swarm primary (if assigned)
3) Mesh best candidate
4) Fanout (optional, best-effort)

Compatibility rule:
- Do not route across capability versions unless the caller explicitly requests
  negotiation/fallback.

## Envelope Conventions (Proposed)

For universal comm envelopes carrying mesh/swarm control-plane messages:

- `kind`: `mesh` or `swarm`
- `topic`:
  - mesh advertise: `mesh.capability.advertise.v1`
  - swarm heartbeat: `swarm.membership.heartbeat.v1`
  - swarm assignment: `swarm.provider.assignment.v1`

## Failure Modes to Test

- Mesh offline: routing still works locally.
- Swarm offline: routing still works with best-effort fallback.
- NATS offline: outbox ensures eventual delivery.
- Restart sender: ack cursor and outbox replay behave correctly.
- Restart receiver: dedupe persistence prevents reprocessing.

## Notes

- Mesh/Swarm are control-plane overlays. Hive reliability remains the source of
  truth for delivery (outbox + ack + replay).
