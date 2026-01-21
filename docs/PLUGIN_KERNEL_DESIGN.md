# Plugin Kernel & Event Bus Design

This document defines the kernel-facing interfaces for plugins, capability
registration, and event routing. The JSON-RPC runner and runtime manager are
implemented in `core/plugin_runner.py` and `core/plugin_runtime.py`; other
sections remain design guidance.

## Goals
- Keep the kernel small, stable, and contract-driven.
- Allow plugins to run independently or under the hub.
- Provide capability discovery and graceful degradation.
- Support replaceable adapters and external services.

## Core Concepts

### 1) Plugin Manifest
Each plugin publishes a `PluginManifest` (see `contracts/`) that declares:
- plugin metadata (name, version, entry)
- capabilities (with versions and contract references)
- dependency hints (optional vs required)

The kernel treats the manifest as the source of truth.

### 2) Capability Registry
The kernel aggregates plugin manifests into a capability registry:
- `capability -> providers`
- `provider -> version`
- `contract -> direction (produces/consumes)`

Workflow orchestration uses this registry to decide what is available.

### 3) Event Envelope
All events are wrapped in `EventEnvelope`:
- versioned `schemaName`/`schemaVersion`
- `traceId` and `correlationId` for workflow tracing
- `source` metadata for auditing and debugging

Events can be emitted in-process, to WebSockets, or to IPC channels.

## Plugin Lifecycle

### States
`discovered -> registered -> initializing -> running -> degraded -> stopped`

### Lifecycle hooks
- `setup()` for initialization
- `shutdown()` for cleanup
- optional `health()` for readiness reporting

### Failure handling
- init failure: kernel marks plugin as `degraded` and continues
- runtime failure: circuit breaker opens, retries with budget

## Kernel Interfaces (Proposed)

### PluginManager
- `discover()` -> read manifests from `plugins/*/aas-plugin.json`
- `load(name)` -> load plugin module by entry path
- `start(name)` -> call `setup()`, register capabilities
- `stop(name)` -> call `shutdown()`, remove from registry
- `get_capability(name, version?)` -> provider info

### EventBus
- `publish(event: EventEnvelope)`
- `subscribe(event_type: str, handler)`
- `subscribe_capability(capability, handler)`
- adapters: `InProcBus`, `WebSocketBus`, `IpcBus`

### Orchestrator (Workflow)
- `run(workflow_id, steps[])`
- checks capability availability per step
- degrades to `skipped` when capability is missing

## Resilience Patterns
- Timeouts on all external calls
- Circuit breaker per capability provider
- Retry budgets per workflow (no infinite loops)
- Bulkheads: limit concurrency per plugin/provider

## Integration with Submodules
- Merlin, MyFortress, Maelstrom, AndroidApp are treated as external services.
- Each exposes a versioned API and translator to AAS canonical models.
- Kernel interacts via contract calls, never direct imports.

## Acceptance Criteria (Design)
- Kernel can load with zero plugins and remain healthy.
- All plugin failures are isolated; kernel stays running.
- Capability registry is queryable at runtime.
- Events are traceable end-to-end via `traceId`.
