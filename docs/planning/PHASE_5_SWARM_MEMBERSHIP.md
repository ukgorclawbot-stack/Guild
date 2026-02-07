# Phase 5 Design: Swarm Membership + Failover

This doc defines the Phase 5 MVP for the Swarm: membership, liveness, and
deterministic provider assignment.

The Swarm answers:
- "Who is primary for capability X right now?"

The Swarm does NOT:
- provide delivery guarantees (Hive still owns outbox/ack/replay)
- require consensus (MVP can be single coordinator)

## Inputs

Membership heartbeats from nodes.

Capability addressing:
- Use `capabilityId = "{name}@{version}"`.
- See: `docs/planning/CAPABILITY_ID_AND_ROUTING.md`.

Contract (proposed):
- `contracts/schema/swarm-membership-heartbeat.v1.schema.json`
- `$id`: `https://aas.local/contracts/swarm-membership-heartbeat/v1`

Heartbeat content (minimum):
- `nodeId` (stable identity for the node)
- `instanceId` (process/run identity)
- `emittedUtc`
- `ttlSec`
- `health`:
  - `status` (ok/degraded/down)
  - `summary` (optional)
- `capabilities` (array of capabilityId strings)

## State Model

Liveness table:
- `members: Dict[node_id, MemberState]`

Member is considered live if:
- `now <= last_heartbeat + ttl_sec`

## Assignments

Contract (proposed):
- `contracts/schema/swarm-provider-assignment.v1.schema.json`
- `$id`: `https://aas.local/contracts/swarm-provider-assignment/v1`

Assignment content (minimum):
- `capabilityId`
- `epoch` (monotonic integer or uuid)
- `primary` (provider identity)
- `secondaries` (provider identities)
- `computedUtc`

## Deterministic Selection Rule (MVP)

Given providers for a capability, sort providers by:
1) health (ok > degraded)
2) weight (optional; default 0)
3) last_seen (most recent first)
4) provider_key (lexicographic)

Primary is first; secondaries are the next N.

Notes:
- The sort makes selection deterministic without shared randomness.
- Later phases can add consistent hashing or explicit priority weights.

## Router Integration

When swarm assignments exist:
- prefer swarm primary if it is live
- fall back to local provider or mesh hint if swarm is unavailable

## Failure Modes

- Coordinator restart: assignments recompute; epoch changes; router tolerates it.
- Node restart: instance_id changes; liveness is based on heartbeats.
- Partition: stale assignments expire by TTL; router falls back.

## Tests (Planning)

- TTL expiry: node removed when heartbeat expires.
- Determinism: same inputs yield same primary.
- Failover: when primary expires, next provider becomes primary.

## Example Payloads

Membership heartbeat:

```json
{
  "schemaName": "SwarmMembershipHeartbeat",
  "schemaVersion": "1.0.0",
  "emittedUtc": "2026-02-06T12:00:00Z",
  "ttlSec": 10,
  "nodeId": "node-a",
  "instanceId": "dev-01",
  "health": { "status": "ok" },
  "capabilities": ["screen.capture@1.0.0", "mouse.control@1.0.0"],
  "labels": { "region": "local" }
}
```

Provider assignment:

```json
{
  "schemaName": "SwarmProviderAssignment",
  "schemaVersion": "1.0.0",
  "computedUtc": "2026-02-06T12:00:05Z",
  "epoch": "42",
  "capabilityId": "screen.capture@1.0.0",
  "primary": { "hiveId": "local", "instanceId": "dev-01", "componentId": "plugins.game_automation" },
  "secondaries": [
    { "hiveId": "local", "instanceId": "dev-02", "componentId": "plugins.game_automation" }
  ],
  "coordinator": { "nodeId": "node-a", "instanceId": "dev-01" }
}
```
