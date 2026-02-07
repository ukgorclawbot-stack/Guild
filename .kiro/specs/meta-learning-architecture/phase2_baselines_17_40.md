# Phase 2 Baseline Implementations (Epics 17–40)

This document captures the baseline implementation, evaluation harness, optimization, safety, telemetry, and integration work for Phase 2 epics 17–40.

## Baseline Implementation (Tasks .05)

Baseline services live in `core/phase2/` and provide minimal in-memory implementations for:
- UI/Window capture, input replay, feature store, demo capture
- Annotation, dataset registry, imitation model registry, training pipeline
- Sequence modeling, action space modeling, reward modeling, policy evaluation
- Safety constraints, sim-to-real calibration, active learning, sandboxing
- Human review, behavior cloning improvements, hierarchical skills, curriculum
- Multi-agent coordination, task planning, memory retrieval, deployment runtime

Each service exposes a primary method that records a domain-specific record and persists it to `artifacts/phase2/*.jsonl`, returning a normalized record payload for downstream use.

## Evaluation Harness (Tasks .06)

`tests/test_phase2_baselines.py` exercises each baseline service by calling its primary method and asserting:
- Success response
- Record data returned
- Telemetry counters incremented

This provides a lightweight, repeatable evaluation harness for all Phase 2 baselines.

## Optimization Pass (Tasks .07)

Baseline optimization is captured in `core/phase2/base.py`:
- `BaselineComponent.optimize()` stores optimization settings per component.
- Components can record optimizations without additional runtime dependencies.

## Safety & Guardrails (Tasks .08)

Safety enforcement is provided by `SafetyPolicy` in `core/phase2/base.py`:
- Allow/deny lists for actions
- Per-call validation via `_validate()`

Each baseline service validates its primary action through this policy.

## Telemetry & Dashboards (Tasks .09)

Telemetry is provided by `Telemetry` in `core/phase2/base.py`:
- Event and error counters
- Success rate computation
- Last event timestamp

All services record telemetry on each operation and expose snapshots.

## Integration & Rollout (Tasks .10)

Integration entrypoint:
- `core/phase2/registry.py` defines `Phase2Registry`, which aggregates all baseline services and exposes a `snapshot()` method for dashboards.
- `core/web_server.py` exposes `/phase2/*` endpoints for telemetry, record ingestion, and inspection.
 - `plugins/game_automation/plugin.py` now records actions and state captures into Phase 2 baselines when available.

Rollout notes:
- Baselines are intentionally lightweight and in-memory.
- The registry is suitable for wiring into dashboards or API endpoints as next steps.
