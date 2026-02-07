# Phase 4/5 Acceptance Tests (Planning)

This doc defines the minimum acceptance test suite to consider Phase 4 (Mesh)
and Phase 5 (Swarm) MVP-ready.

The intent is to keep tests deterministic and small.

## Contract and Example Validation

Acceptance:
- New schema files exist under `contracts/schema/`:
  - `mesh-capability-advertisement.v1.schema.json`
  - `swarm-membership-heartbeat.v1.schema.json`
  - `swarm-provider-assignment.v1.schema.json`
- Payload examples exist:
  - `contracts/examples/mesh-capability-advertisement.v1.example.json`
  - `contracts/examples/swarm-membership-heartbeat.v1.example.json`
  - `contracts/examples/swarm-provider-assignment.v1.example.json`
- Control-plane envelope examples exist (EventEnvelope wrappers):
  - `contracts/examples/control-plane/*.sample.json`

Notes:
- Envelope validation and payload validation are separate.
- Until contracts tooling is updated to recognize the new schemaName values,
  validate payload examples using the explicit schema file ("checkfile" style).

## Phase 4 Mesh MVP Tests

Ingestion + storage:
- Ingest a `MeshCapabilityAdvertisement` and it becomes queryable by `capabilityId`.
- Refresh: a newer advertisement from the same provider replaces older state.
- TTL expiry: entry is removed or marked invalid after `emittedUtc + ttlSec`.

Query surface:
- `get_providers(capabilityId)` returns a stable ordering.
- Unknown capability returns empty list.

Correctness constraints:
- Mesh offline: router still resolves local providers.
- Mesh data is stale: router does not crash; selection is best-effort.

## Phase 5 Swarm MVP Tests

Membership:
- Heartbeat ingestion registers member as live.
- TTL expiry removes member from live set.
- Node restart (instanceId changes) updates liveness without leaving ghost entries.

Assignments:
- Determinism: same membership inputs yield same primary.
- Failover: when primary expires, next provider becomes primary.
- Epoch increments/changes on recomputation.

Observability:
- Current membership and current assignments can be dumped for debugging.

## Router Integration Tests (Phase 4/5)

Selection order:
- Local provider wins when present and healthy.
- Swarm assignment overrides mesh hint.
- Mesh hint is used only when local and swarm are missing.

Version safety:
- Router does not route `name@version` to a different version.

Loop prevention:
- Event sinks/bridges do not re-publish control-plane messages endlessly.
- Self-ignore by `source.instanceId == AAS_INSTANCE_ID` remains effective.
