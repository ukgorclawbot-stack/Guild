# Self-* Autonomy Program (Draft)

This doc adapts the "self-*" (self-healing, self-learning, self-adaptation,
self-management) scaffold into AAS terms.

Guiding constraints (AAS):
- externalized, contract-first state (memory), not weight updates
- strict kernel/plugin boundaries
- micro-batched execution + auditability
- safety-first with reversibility

## Core self-* capabilities (AAS mapping)

### 1) Self-healing

Definition:
- detect failures and restore service automatically.

Primary mechanisms:
- monitoring signals + thresholds
- safe automated interventions ("safe mode")
- retries/backoff, circuit breakers
- rollback for configuration changes

Where it maps:
- `docs/planning/AI_MONITORING_AND_INTERVENTIONS.md`
- strict envelope/schema validation as early warning

Planned control-plane topics:
- `memory.health.v1` (already drafted)
- `ops.alert.v1` (planned)
- `ops.intervention.v1` (planned)

### 2) Self-learning

Definition:
- improve behavior over time.

AAS posture:
- do not require online weight updates for MVP
- learn via:
  - policy updates (ingestion/replication/consolidation)
  - feedback signals (`MemoryFeedback`)
  - golden eval suites for model upgrades

Planned levers:
- `MemoryIngestionPolicy`
- `MemoryReplicationPolicy`
- `MemoryConsolidationPolicy`
- `MemoryEmbeddingConfig` (Phase 3.6)

### 3) Self-adaptation

Definition:
- adjust parameters/config based on performance.

Safe adaptation strategy:
- start as "recommendations" only
- require explicit adoption decision for production changes
- bound changes with:
  - max deltas
  - TTL for experimental settings
  - automatic rollback triggers

Where it maps:
- config precedence and policy distribution rules
- drift detection (config drift, goal drift)

### 4) Self-management

Definition:
- orchestrate components, allocate resources, manage lifecycle.

MVP focus:
- task processing lanes and batching for inference scheduling
- plugin/hive orchestration via capability routing
- safe lifecycle actions: restart/reload/disable optional features

Resource-aware routing:
- monitor CPU/GPU pressure and shed background load when needed
- route embedding and batch similarity computations toward idle GPU resources
- always keep a CPU-only debug mode

Where it maps:
- `docs/planning/TASK_PROCESSING_LANES_AND_BATCHING.md`
- hive outbox/replay for durable operations

## Layered architecture scaffold

Layer 1: Monitoring and observability
- traces, metrics, logs
- schema validation failures, outbox backlog, lane queue metrics

Layer 2: Intelligence core (decision-making)
- drift detectors
- policy evaluators
- knowledge base (Tier 1 memory)

Layer 3: Action and control
- intervention executor (safe operations)
- validation gates before applying changes
- rollback for policy/config changes

Layer 4: Feedback and evolution
- feedback ingestion
- policy refinement proposals
- weekly narrative digest (quiet KPI)

## Roadmap alignment (12-month shape)

Phase 1 (Weeks 1-4): Foundation
- baseline monitoring signals + quiet KPI digest
- config snapshots + drift baselines

Phase 2 (Weeks 5-12): Intelligence
- anomaly detection rules (start heuristic)
- first self-healing playbooks (safe mode + shed load)

Phase 3 (Weeks 13-20): Autonomy
- controlled automation of interventions
- lane scheduling + background load shedding

Phase 4 (Weeks 21+): Evolution
- semantic memory optional enhancements
- policy tuning loops with human approval

## Success metrics (candidate KPIs)

Reliability:
- MTTD / MTTR
- availability (uptime)
- outbox backlog time to drain

Safety:
- schema validation failure rate
- policy violation rate

Quality:
- task success rate by capability
- user feedback distribution (MemoryFeedback)

Resource efficiency:
- tokens/sec per lane
- p95 latency for interactive lane under background load

## Risk mitigation

Risks:
- emergent behavior (automation doing the wrong thing)
- runaway policy changes
- memory pollution

Countermeasures:
- start with recommendations; gate promotions with explicit decisions
- strict bounds + rollback triggers
- policy-driven ingestion and consolidation
