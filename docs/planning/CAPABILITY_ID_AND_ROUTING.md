# Capability IDs and Routing (Draft)

This doc defines:
- how to construct a stable `capabilityId`
- how router selection uses Local + Swarm + Mesh layers

It complements:
- `contracts/schema/capability.v1.schema.json`
- `contracts/schema/plugin-manifest.v1.schema.json`
- `docs/planning/HIVE_SWARM_MESH_SPEC.md`

## CapabilityId

Definition:
- `capabilityId = "{name}@{version}"`

Source of truth fields:
- `name` and `version` from the `Capability` schema (used inside PluginManifest)

Constraints:
- `name`: non-empty string
- `version`: non-empty string (recommended: semver)

Examples:
- `screen.capture@1.0.0`
- `hub.plugin.invoke@1.0.0`

Planned memory capability examples:
- `memory.store@1.0.0`
- `memory.query@1.0.0`

Parsing:
- Split on the last `@` to allow names that may contain `@` in the future.

## Provider Identity

When Mesh/Swarm refer to a provider, use the triple:
- `hiveId`
- `instanceId`
- `componentId`

Notes:
- `hiveId` is the fault domain label (can be `local`, `merlin`, etc.).
- `instanceId` is the runtime process identity (`AAS_INSTANCE_ID`).
- `componentId` is the provider component (plugin id, module id, service id).

Optional:
- `nodeId` can be included when the provider is a whole node.

## Router Selection (Layered)

Selection order:
1) Local provider (fast path; correctness-first)
2) Swarm primary (deterministic failover)
3) Mesh best candidate (best-effort discovery)
4) Optional fanout (only for explicitly best-effort operations)

### Local Provider

Local selection uses the in-process capability registry.

Recommendation:
- Local registry should expose a query that returns a list of providers for a
  `capabilityId`, sorted by local preference.

### Swarm Primary

Swarm provides a deterministic assignment per `capabilityId`.

Router rule:
- If swarm assignment exists and the primary provider is live, route to it.
- If primary is not live, try secondaries in order.

### Mesh Best Candidate

Mesh provides a provider list per `capabilityId`.

Router rule:
- Use mesh only as a hint layer.
- Timebox any mesh lookup (or treat it as cache-only).

## Minimal Interfaces (Planning)

Router-facing interfaces (Python-style, pseudo):

```python
def get_local_providers(capability_id: str) -> list[Provider]:
    ...

def get_swarm_assignment(capability_id: str) -> SwarmAssignment | None:
    ...

def get_mesh_providers(capability_id: str) -> list[Provider]:
    ...

def route(capability_id: str) -> Provider | None:
    ...
```

## Versioning / Compatibility

Rule:
- A request for `name@version` must not be routed to a different version unless
  the caller explicitly asks for compatibility fallback.

Optional future enhancement:
- Add a negotiation layer:
  - request `name@^1` (range)
  - resolve to highest compatible provider
