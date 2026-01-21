# Capability Runner Spec

This document defines a standard, compatibility-first execution path for
calling plugin capabilities from the kernel. The goal is to enforce graceful
degradation, timeouts, and resilience in one place.

## Goals
- Capability calls are contract-driven and versioned.
- Failures are contained (timeouts, retries, circuit breakers).
- Missing capabilities degrade to `skipped`, not `crash`.
- All calls emit traceable events and metrics.

## Core Types
```
CapabilityRequest:
  - capability: string
  - version: string (optional)
  - payload: dict
  - correlation_id: string (optional)
  - timeout_s: float (optional)
  - retry_policy: RetryPolicy (optional)

CapabilityResult:
  - status: success | failed | skipped
  - provider: string (plugin name, if selected)
  - output: dict (optional)
  - error: string (optional)
  - trace_id: string
```

## Runner Behavior
1. Discover providers from `core.plugin_manager.capabilities`.
2. If no provider matches, return `skipped` and emit `capability.missing`.
3. Select provider (first by default; future: priority/routing rules).
4. Execute via `ResilientExecutor`:
   - `RetryPolicy` (default + overrides)
   - `CircuitBreaker` per capability
   - `Bulkhead` per capability
   - `timeout_s` enforced
5. Emit events:
   - `capability.requested`
   - `capability.completed` or `capability.failed`
6. Return `CapabilityResult`.

## Event Envelope
All events use `EventEnvelope` (`contracts/schema/event-envelope.v1.schema.json`)
and carry `trace_id` + `correlation_id` for workflow tracing.

## Optional Hooks
- Pre-flight contract validation (JSON Schema).
- Provider health checks and latency sampling.
- Routing rules (ex: provider affinity, feature flags).

## Reference Implementation Targets
- `core/orchestrator.py` for orchestration state and capability checks.
- `core/resilience.py` for timeout/retry/bulkhead/circuit breaker.
- `core/event_bus.py` for event emission.
