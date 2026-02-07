# Resource-Aware AI: Dynamic Compute Allocation (Draft)

This doc plans a resource-aware layer that monitors available hardware and
routes work to keep the system responsive and efficient.

It is designed for AAS constraints:
- micro-batched execution
- safety-first, reversible interventions
- lane-based scheduling for inference workloads

## Core principles

- Continuous resource monitoring (CPU/GPU/RAM/disk IO/network).
- Dynamic task routing based on utilization.
- Prefer low-latency for interactive lanes.
- Bias toward using underutilized resources only when the overhead is justified.
- Always support "CPU-only" mode for debugging.

## Architecture (planned)

### 1) Resource Monitor

Responsibilities:
- emit periodic resource snapshots
- detect imbalance (CPU saturated, GPU idle, etc.)

Output:
- `ResourceSnapshot` events

### 2) Adaptive Task Router

Responsibilities:
- route tasks to resources based on:
  - lane (`interactive`, `background`, `batch`)
  - current utilization
  - historical task profiles

Outputs:
- `ResourceRoutingDecision` events (auditable)

### 3) Resource Bias Engine

Responsibilities:
- decide when to use an alternative resource despite overhead

Controls:
- thresholds ("idle" cutoffs)
- overhead tolerance

Configuration:
- `ResourceRoutingPolicy`

## Integration with lanes/batching

This layer complements:
- `docs/planning/TASK_PROCESSING_LANES_AND_BATCHING.md`

Rules of thumb:
- interactive lane wins (low p95 latency)
- training/eval jobs run in background/batch
- semantic embeddings belong to background

## "Unconventional" optimizations (optional)

Some workloads can be offloaded to GPU even if not classic DL:
- large embedding similarity computations
- bulk vector/matrix operations

Safety posture:
- do not mandate unconventional offloads in MVP
- require feature flags and CPU fallback

## Monitoring signals

- CPU p95
- GPU utilization
- RAM pressure
- queue wait per lane
- routing decisions (counts by route)
- override mode usage (CPU-only)

## Acceptance (Planning)

- Interactive p95 stays within target during background load.
- Router decisions are auditable and reversible.
- CPU-only mode is always available.
