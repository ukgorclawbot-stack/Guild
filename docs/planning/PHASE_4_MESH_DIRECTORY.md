# Phase 4 Design: Mesh Directory (Discovery Overlay)

This doc defines the Phase 4 MVP for the Mesh: a best-effort discovery overlay.

The Mesh answers:
- "Who can provide capability X?"

The Mesh does NOT:
- provide delivery guarantees
- provide correctness guarantees
- replace Hive reliability (outbox/ack/replay)

## Inputs

The Mesh ingests capability advertisements.

Capability addressing:
- Use `capabilityId = "{name}@{version}"`.
- See: `docs/planning/CAPABILITY_ID_AND_ROUTING.md`.

Canonical Mesh use-cases:
- advertise memory providers (e.g. `memory.store@1.0.0`)
- advertise swarm coordinators and assignment providers

Contract (proposed):
 - `contracts/schema/mesh-capability-advertisement.v1.schema.json`
 - `$id`: `https://aas.local/contracts/mesh-capability-advertisement/v1`

Advertisement content (minimum):
- `capabilityId` (string; recommended format: `name@version`)
- `provider`:
  - `hiveId`
  - `instanceId`
  - `componentId` (e.g. plugin id)
  - `nodeId` (optional)
- `transports` (array of strings; examples: `event_bus`, `nats`, `outbox`, `plugin_rpc`)
- `contracts` (array; optional)
- `labels` (object string->string; optional)
- `ttlSec` (integer)
- `emittedUtc` (RFC3339 timestamp)

## Storage Model

In-memory index with TTL expiry:
- `by_capability_id: Dict[str, List[ProviderEntry]]`
- `by_provider_key: Dict[str, Dict[str, ProviderEntry]]`

Provider key recommendation:
- `provider_key = f"{hive_id}/{instance_id}/{component_id}"`

Expiry rule:
- entry is valid if `now <= emittedUtc + ttlSec`

## Query Surface (MVP)

Internal API (Python first):
- `get_providers(capability_id) -> List[ProviderEntry]`
- `get_capabilities(provider_key) -> List[str]`

Optional HTTP later:
- `GET /mesh/providers?capability_id=...`

## Example Payload

```json
{
  "schemaName": "MeshCapabilityAdvertisement",
  "schemaVersion": "1.0.0",
  "emittedUtc": "2026-02-06T12:00:00Z",
  "ttlSec": 30,
  "capabilityId": "screen.capture@1.0.0",
  "provider": {
    "hiveId": "local",
    "instanceId": "dev-01",
    "componentId": "plugins.game_automation"
  },
  "transports": ["event_bus", "nats"],
  "contracts": [
    {
      "id": "https://aas.local/contracts/snapshot/v1",
      "name": "snapshot",
      "version": "1.0.0",
      "direction": "produces"
    }
  ],
  "labels": {
    "region": "local"
  }
}
```

## Example Envelope

```json
{
  "schemaName": "EventEnvelope",
  "schemaVersion": "1.0.0",
  "kind": "mesh",
  "topic": "mesh.capability.advertise.v1",
  "message_id": "msg-123",
  "emitted_utc": "2026-02-06T12:00:00Z",
  "trace_id": "trace-123",
  "payload": { "...": "MeshCapabilityAdvertisement payload" },
  "source": { "component": "mesh-advertiser", "instanceId": "dev-01" }
}
```

## Router Integration

Mesh is a hint layer.

Selection order (same as `docs/planning/HIVE_SWARM_MESH_SPEC.md`):
1) local provider (if available and healthy)
2) swarm primary (if assigned)
3) mesh best candidate (if any)
4) optional fanout (best-effort)

MVP router behavior:
- Do not block on mesh.
- Timebox mesh queries (or treat as cached access only).

## Operational Notes

Mesh availability:
- single-node should not require mesh to function.
- mesh data can be stale; consumers must tolerate it.

## Tests (Planning)

- Expiry: providers disappear after TTL.
- Refresh: newer advertisement overwrites older for same provider/capability.
- Partial fields: missing optional fields do not break ingestion.
