# AAS Native Hosts (Inference + Runtime) - Mini PRD

This document proposes AAS-owned, versioned equivalents to two external building
blocks we currently depend on:

- LM Studio (local model management + OpenAI-compatible inference server)
- Docker (unit lifecycle, isolation, reproducible runs)

The goal is not to reimplement the entire ecosystem from scratch. The goal is to
make AAS own the API surface, contracts, versioning, routing, scheduling, and
observability so we can swap underlying engines without changing callers.

References (existing AAS assets):
- `plugins/local_agent_host/README.md` (OpenAI compat + LM Studio proxy)
- `docs/LOCAL_AGENTS.md` (local agent host integration)
- `docs/LM_STUDIO_SETUP.md` (current LM Studio wiring)
- `docs/planning/TASK_PROCESSING_LANES_AND_BATCHING.md` (lane model)
- `docs/planning/RESOURCE_AWARE_COMPUTE.md` (resource-aware routing)
- `docs/planning/DECISIONS.md` (contracts-first + execution posture)

## Project Overview

Create two versioned control-plane services:

1) AAS Inference Host
- AAS-owned model registry + inference endpoints.
- Keeps OpenAI-compatible endpoints stable while supporting multiple providers
  (LM Studio/Ollama/native backends).

2) AAS Runtime Host
- AAS-owned unit lifecycle manager (run/stop/status/logs).
- MVP: process sandboxing + resource limits + kill-tree semantics.
- Optional backends later: Docker/containerd/OCI.

## Core Features

### A) Inference Host (LM Studio equivalent)

- Versioned contracts and capability IDs:
  - `inference.models.list@1.0.0`
  - `inference.models.load@1.0.0` / `inference.models.unload@1.0.0`
  - `inference.chat@1.0.0`
  - `inference.embeddings@1.0.0`
- Stable compatibility endpoints (for tooling):
  - `GET /v1/models`
  - `POST /v1/chat/completions`
  - `POST /v1/responses`
  - `POST /v1/embeddings`
- Lane-aware routing (interactive/background/batch).
- Auditable decision logging (provider/model/config identity per request).

Local resources:
- Support importing/reading local model metadata from user machine roots.
  Example roots (user-provided):
  - `C:\\Users\\aarog\\.lmstudio`
  - Avoid blanket access like `C:\\Users\\aarog\\*` by default; prefer explicit
    allowlists per feature.

### B) Runtime Host (Docker equivalent)

- Versioned contracts and capability IDs:
  - `runtime.unit.spec@1.0.0`
  - `runtime.unit.run@1.0.0`
  - `runtime.unit.stop@1.0.0`
  - `runtime.unit.status@1.0.0`
  - `runtime.unit.logs@1.0.0`
- MVP backend (Windows-friendly):
  - Subprocess lifecycle with kill-tree semantics.
  - Optional Windows Job Object support (kill-on-close).
  - Resource limit hooks (best-effort; policy-driven).
- Later backends:
  - Docker / Compose
  - containerd / OCI

## Technical Stack

- Language/runtime: Python (AAS), FastAPI for host APIs.
- Isolation baseline: OS process sandboxing (Job Objects on Windows where
  possible).
- Contracts: JSON Schema 2020-12 for payload contracts.

## Constraints

- Contracts-first, versioned interfaces. Callers should depend on capability IDs
  and schema versions, not implementation details.
- Out-of-process execution is default (Decision P0.3).
- Never require Docker/LM Studio to be installed for correctness; treat them as
  optional backends.
- Security posture:
  - Explicit allowlists for filesystem roots.
  - Never read or persist secrets.

## Interfaces

### Capability interfaces

- Runtime:
  - `runtime.unit.run@1.0.0` returns a unit handle + initial status
  - `runtime.unit.status@1.0.0` returns current state + last exit
  - `runtime.unit.stop@1.0.0` stops a unit deterministically

- Inference:
  - `inference.chat@1.0.0` routes to a provider + returns response (streaming
    support is a follow-on)
  - `inference.models.list@1.0.0` exposes AAS-visible models

### Events/envelopes

- `ops.resource.snapshot.v1` already exists (resource monitoring).
- Proposed (future):
  - `ops.runtime.unit.status.v1` (auditable lifecycle)
  - `ops.inference.request.v1` / `ops.inference.result.v1` (telemetry)

## Out of Scope (MVP)

- Full OCI image build/publish parity.
- Full container networking/volume semantics.
- Training/fine-tuning pipelines.
- GPU partitioning/MIG.

## Testing & Validation

- Contract validation:
  - Add JSON Schemas under `contracts/schema/`.
  - Add example payloads under `contracts/examples/`.
- Unit tests:
  - Runtime unit runner: lifecycle + kill-tree behavior (best-effort on CI).
  - Inference: request routing decisions are deterministic for pinned policies.

## Success Criteria

- AAS can start/stop/status a long-running unit without relying on Docker.
- AAS can present a stable OpenAI-compatible surface while switching providers.
- Routing and lifecycle decisions are observable and reproducible.

## Rollout Plan

- Phase 1: Define contracts + implement Runtime Host MVP.
- Phase 2: Add Inference Host contracts + native provider registry (still allow
  LM Studio/Ollama backends).
- Phase 3: Add resource-aware routing and lane enforcement.
