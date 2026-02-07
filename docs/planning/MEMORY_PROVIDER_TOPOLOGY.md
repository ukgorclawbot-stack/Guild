# Memory Provider Topology and Selection (Draft)

This doc defines how memory providers are deployed and how callers select a
provider.

The goal is to keep memory availability high without making the system depend on
global consensus.

## MVP Topology (Tier 1)

Default (Phase 3.5 MVP):
- One durable memory provider per hive.
- The provider is considered part of the hive control-plane.

Reasons:
- A hive is a fault domain.
- Hive outbox/replay provides durability and idempotent recovery.

## Provider Identity

Providers are identified by:
- `hiveId`
- `instanceId`
- `componentId`

For hive memory, recommended:
- `componentId = core.memory` (if implemented in hub)
- or `componentId = plugins.<memory_plugin>` (if implemented as a plugin)

## Discovery

Memory providers must be discoverable.

Recommendation:
- Advertise both capabilities:
  - `memory.store@1.0.0`
  - `memory.query@1.0.0`

Advertisement mechanism:
- Mesh capability advertisements (`MeshCapabilityAdvertisement`)
- Published as EventEnvelopes:
  - `kind: mesh`
  - `topic: mesh.capability.advertise.v1`

## Selection Rules

Caller selection order:
1) Local provider (fast path)
2) Swarm assignment (if multiple providers exist)
3) Mesh hint (best-effort)

### Local provider

If the current hive has a memory provider, callers should use it.

### Swarm assignment

If a hive has multiple memory providers (future), Swarm may assign a primary.

Assignment granularity (recommended):
- per capabilityId:
  - `memory.store@1.0.0`
  - `memory.query@1.0.0`

### Mesh hint

If swarm assignment is unavailable, mesh can return a list of providers.
Callers should treat it as a hint and timebox lookups.

## Failure Modes

- Provider down: callers fall back to local alternatives (if any), otherwise
  return a clear "unavailable" status.
- Mesh down: callers still operate locally.
- Swarm down: callers use local or mesh.

## Scaling Notes

Tier 2 (swarm shared memory) is not required for MVP.

If/when added, it should be derived:
- subscribe to Tier 1 memory events
- materialize a global read model
- never block Tier 1 writes
