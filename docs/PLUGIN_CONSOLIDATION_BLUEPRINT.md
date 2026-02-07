# Plugin Consolidation Blueprint (Hybrid Kernel + Swarm)

Date: 2026-02-05

This blueprint consolidates AAS plugin lifecycles into a single hybrid kernel + swarm model that maximizes freedom for capability/function growth while reducing fragmentation.

## Goals
- Canonical lifecycle: out-of-process runtime + mesh/hive for dynamic swarm behavior.
- Single capability/manifest contract used by registry, runtime, mesh, and UI.
- Unified plugin inventory for consistent state across UI, mesh, and runtime.
- Submodules treated as services/agents via adapter plugins.

## Non-goals
- Immediate rewrite of all plugin logic.
- Removing in-process plugins (kept for privileged/low-latency cases).
- Forcing all plugins into a single language/runtime.

## Canonical Decisions
1) **Execution**: PluginRuntime is canonical (out-of-process).  
2) **Discovery**: Mesh + Inventory is canonical (capability-first).  
3) **Contracts**: `contracts/schema/plugin-manifest.v1.schema.json` and `contracts/schema/capability.v1.schema.json` are the source of truth.  
4) **In-process**: PluginManager becomes a compatibility adapter (not the primary lifecycle).  
5) **Enhanced/Unified**: Unified/Enhanced are SDK layers, not parallel lifecycles.  

## Target Architecture (ASCII)
```
                +-------------------------+
                |        AAS Kernel       |
                | (Hub/Managers/EventBus) |
                +-----------+-------------+
                            |
                            v
                +-------------------------+
                |   PluginInventorySvc    |
                |  (reconciles all state) |
                +-----------+-------------+
                            |
     +----------------------+----------------------+
     |                                             |
     v                                             v
 +-----------+                              +---------------+
 |  Runtime  | <--- JSON-RPC ---> Plugins   |  Mesh / Hive  |
 | Manager   |                              | (capability) |
 +-----------+                              +---------------+
     ^                                             ^
     |                                             |
 +-----------+                              +---------------+
 | Registry  |                              | Submodule     |
 | Manifests |                              | Adapters      |
 +-----------+                              +---------------+
```

## Core Components (Post-Consolidation)
- `core/plugin_runtime.py`: canonical executor, starts plugins, tracks running state.
- `core/plugin_runner.py`: canonical RPC bridge; handshake includes manifest + capabilities.
- `core/plugin_registry.py`: static manifest indexer.
- `core/plugin_manifest.py`: canonical manifest loader/normalizer.
- `core/plugin_intelligence_mesh.py`: capability mesh. Uses canonical capability model.
- `core/plugin_manager.py`: compatibility adapter for in-process plugins (legacy).
- `plugins/enhanced_plugin_system.py`: optional performance/guild wrapper.
- **NEW** `core/plugin_inventory.py`: reconciles registry/runtime/mesh state.
- `core/web_server.py`: UI surfaces query inventory only.

## Canonical Capability Model
Use the contract schema everywhere:
- `Capability` objects with `schemaName`, `schemaVersion`, `name`, `version`,
  `description`, `contracts`, `requires`, and `visibility`.

Actions:
1) Create `core/capability_model.py` (or in `sdk/`) with a single dataclass matching the schema.
2) Replace conflicting capability models:
   - `core/plugin_intelligence_mesh.py` capability dataclass → canonical model.
   - `core/unified_plugin_system.py` capability mapping → canonical model.
   - `core/optimization/plugin_consolidation.py` → either reuse canonical model or
     keep internal metadata but add a conversion layer.

## Canonical Lifecycle States
Define one lifecycle state map used by runtime, mesh, and UI:
- `installed` (manifest exists)
- `running` (runtime process alive)
- `mesh_registered` (capabilities announced)
- `healthy` (heartbeat + health check)
- `degraded` (failed hooks, partial health)
- `offline` (installed, not running)

## Plugin Inventory Service (New)
Responsibilities:
- Merge data from registry, runtime, and mesh.
- Provide a single source of truth for UI and orchestration.
- Emit events on state changes.

Data sources:
- Registry: `core/plugin_registry.get_plugin_registry()`
- Runtime: `core/plugin_runtime.PluginRuntimeManager`
- Mesh: `core/plugin_intelligence_mesh.PluginIntelligenceMesh`

Reconciliation rules:
- **Installed** if a manifest exists OR runtime reports installed.
- **Running** if runtime reports running.
- **Mesh** if mesh has node registered.
- **Capabilities** from manifest; override/augment with mesh when live.
- **Version** from runtime spec; fallback to manifest version.

Expose:
- `GET /plugins/inventory` (replace /plugins/list)
- `GET /plugins/{id}` (full details)

## Canonical Handshake (Runtime ↔ Hub)
When a plugin starts:
1) PluginRunner sends `plugin.hello`:
   - `plugin_id`, `version`, `manifest`, `capabilities`, `commands`, `jobs`, `ui`
2) Runtime registers node in mesh with the capabilities.
3) Inventory merges runtime/mesh data and emits event.

## Submodules as Services
Each submodule gets a lightweight adapter plugin:
- `plugins/merlin_service/`
- `plugins/maelstrom_service/`
- `plugins/myfortress_service/`
- `plugins/androidapp_service/`
- `plugins/library_service/`
- `plugins/workbench_service/`

Adapters implement:
- health ping
- capability declarations
- RPC/HTTP bridge to submodule
- mesh registration

UI shows these under a “Services/Agents” section.

## Migration Plan (Concrete Phases)

### Phase 0 — Schema Alignment (1–2 days)
- Fix capability model mismatch:
  - Update `core/unified_plugin_system.py` capability creation to match contract schema.
  - Update `core/plugin_intelligence_mesh.py` to use canonical model.
- Add `core/capability_model.py` and convert capability creation.
- Add tests:
  - Contract compliance for manifests and capabilities.

Deliverables:
- Capability model unified; unified plugins no longer fail mesh registration.

### Phase 1 — Inventory + Runtime First (2–4 days)
- Add `core/plugin_inventory.py`.
- Update `core/web_server.py` `/plugins/list` to call inventory.
- Runtime registers mesh nodes on `plugin.hello`.
- Inventory events -> event bus.

Deliverables:
- UI shows consistent plugin state.
- Runtime-installed plugins appear in mesh and UI.

### Phase 2 — Adapterization (3–5 days)
- Convert `PluginManager` to “Legacy In-Process Adapter”:
  - It registers into inventory and mesh.
  - It exposes itself as a pseudo-runtime node.
- Deprecate direct mesh registration from `PluginManager`.
- Update plugin templates to use canonical manifest + runtime first.

Deliverables:
- Single lifecycle for both in-process and runtime plugins.

### Phase 3 — Submodule Adapters (3–7 days)
- Build the six service adapters.
- Add capability manifests for each.
- Add health and service info endpoints.

Deliverables:
- Submodules are first-class swarm nodes in UI and mesh.

### Phase 4 — Cleanup (ongoing)
- Deprecate duplicate enhanced/unified plugin bases that aren’t used.
- Remove legacy manifest formats if unused.

## Acceptance Criteria
- Any plugin installed via runtime appears in UI with capabilities.
- Mesh can discover capabilities from runtime plugins.
- In-process plugins appear in the same inventory list.
- Submodules appear as services with health + capability metadata.
- Capability schema is consistent across all systems.

## Risks & Mitigations
- **Risk**: Breaking legacy plugins.  
  Mitigation: keep `PluginManager` adapter and manifest normalization.
- **Risk**: UI confusion between plugins/services.  
  Mitigation: use explicit type tags and UI grouping.
- **Risk**: Capability duplication.  
  Mitigation: Inventory dedup by `capability.name + version`.

## Immediate Next Step (If Approved)
1) Implement `core/capability_model.py` + fix mesh/unified mismatch.
2) Add `core/plugin_inventory.py` + swap UI `/plugins/list` to inventory.
3) Extend runtime handshake to include manifest/capabilities.

