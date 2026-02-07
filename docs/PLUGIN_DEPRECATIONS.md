# Plugin Deprecations & Migration Notes

This document flags legacy entrypoints that should transition to the new plugin scaffolds.
The underlying core modules are still used internally; this is a usage-level migration guide.

## Deprecation Map

| Legacy Direct Usage | Replacement Plugin | Notes |
| --- | --- | --- |
| `core/plugin_inventory.py` endpoints (`/registry/*`, `/plugins/list`) | `plugin_inventory` | Use `/plugins/inventory` or `plugin.inventory.list`. |
| `core/plugin_manager` capability summaries | `capability_registry` | Use `capability.registry.*` for capability queries. |
| Direct workflow orchestration calls | `swarm_coordinator` | Use `swarm.workflow.*` to manage distributed workflows. |
| Direct resource negotiation | `resource_broker` | Use `resource.negotiate`. |
| `core/approval_manager` / Phase2 policy calls | `policy_engine` | Use `policy.*` capabilities. |
| `core/optimization/performance_monitor.py` direct reads | `observability` | Use `obs.metrics.*`. |
| `PluginRuntime.add_scheduled_job` direct calls | `scheduler` | Use `schedule.*`. |
| `core/notification_system.py` direct calls | `notification_hub` | Use `notify.*` capabilities. |
| `core/knowledge_manager.py` direct usage | `knowledge_ingest` / `vector_store` | Use `knowledge.*` or `vector.*`. |
| `eng/validate-contracts.ps1` / manifest scripts | `contract_tester` | Use `contract.validate`. |

## Migration Guidance
- Prefer plugin calls from UI/CLI for consistency, even when running in-process.
- Keep core modules for internal service logic; plugins are the public surface.
- Deprecation here does **not** remove core modules; it redirects entrypoints.
