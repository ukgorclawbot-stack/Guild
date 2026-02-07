# Plugin System Consolidation Blueprint

Goal: unify AAS into a kernel + agent mesh model with a single capability schema,
canonical runtime, and reconciled inventory view.

## Design Principles
- Kernel is minimal: orchestration, safety, registry, and policy.
- Plugins are agents: independent, discoverable, replaceable, and networked.
- Mesh/Hive is the collaboration layer: dynamic capability routing and consensus.

## Canonical Lifecycle
- Canonical: out-of-process PluginRuntime + Mesh/Hive.
- In-process PluginManager becomes a compatibility adapter only.
- UnifiedPluginSystem is the SDK/contract layer, not a runtime.
- EnhancedPluginSystem is an optional wrapper, not a parallel lifecycle.

Rule of thumb:
- Default: run as PluginRuntime node.
- Exception: in-process only for latency or privileged kernel access.

## Inventory and Reconciliation
Owner: Hub, via a PluginInventoryService.

Single consolidated model:
- id
- version
- source (local/runtime/remote)
- installed (bool)
- running (bool)
- mesh_registered (bool)
- capabilities[]
- health
- last_seen

Source of truth by dimension:
- Installed/available -> registry + manifests
- Running -> runtime manager
- Capabilities -> mesh
- Health -> runtime + mesh heartbeat + event bus

UI reads canonical endpoints:
- /plugins/inventory
- /plugins/status
- /capabilities

Legacy compatibility:
- /registry/nodes
- /registry/capabilities
- /registry/status

## Submodules as Services
Submodules (Merlin, MyFortress, Maelstrom, AndroidApp) are first-class agents.

Pattern:
- Service adapter plugin for each submodule.
- Adapter exposes capabilities and health via manifest contract.
- Adapter registers a mesh node for swarm coordination.
- UI shows submodules under Services/Agents, not as normal plugins.

## Contracts
Single manifest contract:
- contracts/schema/plugin-manifest.v1.schema.json
- contracts/schema/capability.v1.schema.json
- contracts/schema/event-envelope.v1.schema.json

All manifests normalize to this schema.

## Boot and Swarm
- Hive core initializes on boot, not only in demo scripts.
- All plugins and submodules register nodes with mesh on start.
- Mesh heartbeat drives availability, capability routing, and health.

## Phased Plan
Phase 1: Manifest unification
- Canonical manifest loader + contract validation.
- Registry reads only canonical manifests.
- CLI uses canonical manifest validation.

Phase 2: Runtime registration bridge
- PluginRuntime hello includes manifest + capabilities.
- Runtime plugins are registered in kernel CapabilityRegistry + mesh.
- Orchestrator can resolve runtime capabilities.

Phase 3: In-process adapter cleanup
- PluginManager becomes adapter or is removed.
- UnifiedPluginBase instantiation standardized via create_plugin() + manifest.

Phase 4: Submodule adapters
- Build service adapters for Merlin/MyFortress/Maelstrom/AndroidApp.
- Register as services in mesh and registry.

Phase 5: UI consolidation
- Control Center uses registry endpoints for unified view.
- Submodule + plugin status in one inventory UI.

## Out of Scope (For Now)
- Multi-host mesh security and auth model
- Full consensus engine across submodules
- Automated capability negotiation and SLA enforcement
