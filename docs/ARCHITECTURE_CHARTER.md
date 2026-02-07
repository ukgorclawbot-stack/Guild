# AAS Architecture Charter (Kernel / Hive / Swarm / Mesh)

This charter defines the macro-level architecture for Aaroneous Automation Suite (AAS).
It is intentionally strict: we enforce boundaries first, then refactor implementation
behind those boundaries.

## Non-Negotiable Invariants

1) Contracts-first boundaries
- Anything that crosses a boundary (kernel <-> plugin, hive <-> hive, node <-> node)
  must be represented as a versioned contract under `contracts/`.
- Backwards-incompatible changes require a new versioned schema.

2) Dependency direction (hard rules)
- `contracts/` imports nothing from the rest of the repo.
- `core/` (kernel) may depend on `contracts/` and standard libraries.
- `core/` must NOT import from `plugins/`.
- `plugins/` must NOT import other plugins (no `plugins.<other_plugin>...`).
- Plugins communicate via:
  - capability invocation (request/response)
  - event publication/subscription
  - namespaced storage (kv)
  - declared interfaces (http/grpc/ws/cli/ipc)

3) Out-of-process by default
- The default execution model for plugins is out-of-process via `core/plugin_runtime.py`
  and `core/plugin_runner.py` (JSON-RPC over stdio).
- In-process plugin loading is dev/test only and must be explicitly enabled.

Operational switch:
- Set `AAS_PLUGIN_EXECUTION_POLICY=runtime_only` to enforce runtime-only execution
  (no in-process fallback).

4) One routing spine
- All invocations go through `core/capability_router.py`.
- Callers do not import plugin implementations.

## Terminology

- Kernel: the control plane (hub process). Owns lifecycle, routing, config, policy.
- Plugin: a data-plane component providing capabilities.
- Capability: a named callable surface (versioned) with optional contract bindings.
- Hive: a fault domain (kernel + components) with health/verification and redundancy.
- Mesh: discovery/routing overlay (who can do X?), not a source of truth.
- Swarm: membership + redundancy/consensus about primaries and failover.

## Canonical Runtime Surfaces

### Plugin Runtime (default)
- Each plugin runs in its own environment/process.
- Hub <-> plugin protocol: JSON-RPC 2.0 (stdio)
  - Hub -> plugin: `plugin.health`, `plugin.commands.list`, `plugin.command.invoke`,
    `plugin.jobs.run`, `plugin.ui.describe`, `plugin.shutdown`
  - Plugin -> hub: `hub.log`, `hub.events.emit`, `hub.config.get`, `hub.secrets.get`,
    `hub.storage.kv_get`, `hub.storage.kv_put`, `hub.agent.message`

### In-process (allowed only when explicitly enabled)
- Used for dev tooling, tests, and transitional adapters.
- Must still register capabilities via manifests and be callable via the router.

## Hive / Swarm / Mesh Hybrid Model

### Hive (local composition + reliability)
- A hive must provide:
  - health snapshot
  - verification loop (optional)
  - repair loop (optional)
  - heartbeat emission
  - redundant messaging (durable outbox + ack/dedupe)

### Mesh (discovery overlay)
- A mesh can:
  - recommend providers for a capability
  - support best-effort fanout and collaboration
- A mesh must not be required for correctness.

### Swarm (redundancy)
- Swarm membership tracks:
  - nodes (hives/plugins)
  - liveness
  - capability advertisements
  - primary/secondary provider assignment

## Universalized Communication Envelope

All transports (event bus, outbox, NATS, JSON-RPC, gRPC, WS) must be mappable to a
single logical envelope:

- `message_id` (global unique)
- `timestamp` (UTC ISO8601)
- `trace_id` / `correlation_id`
- `source` (node/hive/plugin)
- `target` (optional)
- `kind`: `event | request | response | command | heartbeat | ack`
- `topic` (event type) OR `capability` (rpc name)
- `schema_ref` (contract id/version)
- `payload` (contract-shaped)

Outbox is the durable source of truth. Bus transports are fast paths.

Instance identity:
- Each hub instance should have a stable `AAS_INSTANCE_ID` so NATS bridges can
  ignore locally-published messages and prevent duplicate local processing.

Envelope contracts:
- Base envelope: `contracts/schema/aas-comm-envelope.v1.schema.json`
- Hive reliability envelope: `contracts/schema/hive-comm-envelope.v1.schema.json`
- Event bus envelope: `contracts/schema/event-envelope.v1.schema.json`
- Agent gateway envelope: `contracts/schema/agent-envelope.v1.schema.json`

Contract validation:
- CI should validate representative envelopes against these JSON schemas to
  prevent silent drift.

### Hive Messaging

Hive reliability messaging (heartbeats, verify/repair status, ACKs) uses the
`HiveCommEnvelope` contract:

- Contract: `contracts/schema/hive-comm-envelope.v1.schema.json`
- Runtime implementation: `core/comm/envelope.py`
- Channels: in-proc `event_bus`, durable `outbox`, optional `nats`

Durability + reconnect:
- Outbox entries can be replayed to NATS after reconnect to ensure the fast-path
  eventually receives durable messages.

## Migration Strategy (Macro -> Micro)

1) Enforce boundaries (dependency firewall)
- Add static checks that detect:
  - `core/` importing `plugins/`
  - a plugin importing another plugin
- Use a baseline to prevent new violations while we migrate.

2) Make plugin runtime the default
- Start plugins via `PluginRuntimeManager` unless explicitly opted into in-proc mode.
- Keep in-proc loading only for transitional adapters and tests.

3) Normalize manifests + capability registry
- One manifest schema (`PluginManifest v1`) and one capability registry.
- Visibility/export rules enforced centrally.

4) Unify hive reliability + hive composition
- Reliability: verify/repair/outbox/ack
- Composition: local components + mesh sync

5) Submodules become true hives
- Treat submodules as external nodes integrated via versioned interfaces, not imports.
