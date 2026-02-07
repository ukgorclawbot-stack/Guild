# Decisions Log

This is a living decision record. Each decision has:
- an ID
- a status: proposed | accepted | superseded
- a date
- the decision and rationale
- implications (what changes in code/ops)

## Active Decisions

| ID | Status | Date | Decision |
|---|---|---:|---|
| P0.1 | accepted | 2026-02-06 | Track artifacts runtime registry/state JSONs (allowlist) and ignore the rest of `artifacts/`. |
| P0.2 | accepted | 2026-02-06 | Ignore `.vscode/**` entirely (no team standardization). |
| P0.7 | accepted | 2026-02-06 | Ignore large generated strategy synth outputs under `docs/strategies/`. |
| P0.8 | accepted | 2026-02-06 | Ignore additional local virtualenv directories (platform/tool specific). |
| P0.9 | accepted | 2026-02-06 | Schema drafts: Draft7 for runtime envelope validation; 2020-12 allowed for payload contracts validated by tooling. |
| P0.3 | accepted | 2026-02-06 | Out-of-process execution is the default; in-process plugin loading is dev-only. |
| P0.4 | accepted | 2026-02-06 | Universal comm is contracts-first: envelopes are versioned, normalized at boundaries, and can be strict-validated in CI/runtime. |
| P0.5 | accepted | 2026-02-06 | Hive/swarm/mesh semantics: Hive=fault domain + reliability, Mesh=discovery overlay, Swarm=membership+redundancy/failover. |
| P0.6 | accepted | 2026-02-06 | OpenCode stability constraint: only small, path-scoped batches; avoid large stdout outputs. |
| P4.1 | accepted | 2026-02-06 | Control-plane (mesh/swarm) messages publish on `aas.events` initially; dedicated subjects are a future optimization. |
| M0.1 | proposed | 2026-02-06 | Introduce a contextual + shared memory layer as a control-plane service (Tier 0 local, Tier 1 hive durable, Tier 2 best-effort). |
| M0.2 | proposed | 2026-02-06 | MVP memory topology: one Tier 1 durable provider per hive; advertise `memory.store@1.0.0` and `memory.query@1.0.0`; select local first. |
| M0.3 | proposed | 2026-02-06 | Memory removal supports TTL by default; explicit delete is supported via `MemoryDelete` for immediate cleanup of ephemeral namespaces. |
| M0.4 | proposed | 2026-02-06 | Tier 2 global memory is a derived read model from allowlisted Tier 1 events; it is best-effort and preserves origin provenance. |
| M0.5 | proposed | 2026-02-06 | Tier 2 replication is governed by an explicit `MemoryReplicationPolicy` contract (allowlist-driven). |
| M3.6.1 | proposed | 2026-02-06 | Semantic memory is best-effort and never a correctness dependency; base memory ops must work without embeddings. |
| M3.6.2 | proposed | 2026-02-06 | Embedding provider selection is driven by a versioned `MemoryEmbeddingConfig` (local by default; optional distribution on comm bus). |
| M3.5.1 | proposed | 2026-02-06 | Memory ingestion is policy-driven: `MemoryIngestionPolicy` governs infer/raw mode, confidence gating, and delete allowance. |
| M3.5.2 | proposed | 2026-02-06 | Memory consolidation is policy-driven and conservative; it reduces bloat by creating summary keys, without deleting originals by default. |
| A0.1 | proposed | 2026-02-06 | Self-* posture: start with monitoring + recommendations; move to automation gradually with bounded changes and rollback triggers. |
| A1.1 | proposed | 2026-02-06 | "AI builds AI" posture: treat model building as a bounded AutoML pipeline; promotion is recommendation-only by default with explicit approval gates. |
| A1.2 | proposed | 2026-02-06 | Personalized LLM posture: start with LITE (LoRA/QLoRA) + eval gates; scale to MAX only with data governance + compute budgets + reproducible lineage. |
| O0.1 | proposed | 2026-02-06 | Resource-aware routing is allowed but must be policy-driven, auditable, and must always support CPU-only debug mode. |
| U0.1 | proposed | 2026-02-06 | Persona/fascia system is allowed, but it cannot override safety policies; switches must be scoped, auditable, and reversible. |
| O0.2 | proposed | 2026-02-06 | Emit startup `ConfigSnapshot` events and drift `DriftSignal` events to detect configuration drift across nodes/environments. |
| O0.3 | proposed | 2026-02-06 | Automated interventions are expressed as explicit `OpsIntervention` commands with audit trails; dry-run is the default. |
| O0.4 | proposed | 2026-02-06 | Quiet KPI reporting uses a `WeeklyDigest` contract emitted as `ops.weekly.digest.v1` for narrative summaries and action recommendations. |
| B0.1 | proposed | 2026-02-06 | Self-building code generation is contract-driven: produce plans first, run in dry-run by default, and require tests/validation before applying scaffolds. |

## Details

### P0.1 - Artifacts Allowlist (Accepted)

Decision:
- Treat `artifacts/` as ignored-by-default.
- Keep only these paths tracked (source-of-truth runtime state):
  - `artifacts/runtime*.json`
  - `artifacts/runtime.d/*.json`
  - `artifacts/tray_state.json`
  - `artifacts/handoff/registry.json`

Rationale:
- These represent configuration/runtime registry state that can be meaningful across machines.
- Most other artifacts (logs, reports, health snapshots, databases) are generated and create churn.

Implications:
- `.gitignore` must ignore `artifacts/**` and then explicitly unignore the allowlist.
- `git rm --cached` must untrack any previously-tracked artifact outputs outside the allowlist.

### P0.2 - Ignore .vscode (Accepted)

Decision:
- Ignore `.vscode/**` and untrack any `.vscode/*` files currently tracked.

Rationale:
- Team standardization via IDE settings increases churn and often encodes personal preferences.
- Reduces diff noise and avoids platform-specific path/debug config divergence.

Implications:
- `.gitignore` includes `.vscode/`.
- `git rm --cached -r .vscode`.

### P0.3 - Execution Model (Accepted)

Decision:
- Default execution model for plugins is out-of-process.
- In-process plugin loading is only used for dev/test and must be explicitly enabled.

Rationale:
- Enforces kernel/plugin boundaries.
- Improves fault isolation.

Implications:
- `AAS_PLUGIN_EXECUTION_POLICY=runtime_only` is a supported enforcement mode.

### P0.4 - Universal Comm Contracts + Normalization (Accepted)

Decision:
- All transports must be mappable to a universal envelope shape.
- Normalize envelopes at ingress boundaries.
- Optionally validate inbound/outbound envelopes against JSON schemas.

Rationale:
- Prevents identity drift (forked message IDs/traces) across hops.
- Makes redundancy, observability, and routing deterministic.

Implications:
- Keep envelope schemas under `contracts/schema/`.
- Provide strict validation tests in CI.

### P0.5 - Hive/Swarm/Mesh Semantics (Accepted)

Decision:
- Hive: fault domain with reliability loops, outbox/replay/ack/dedupe.
- Mesh: discovery overlay, best-effort routing hints.
- Swarm: membership + redundancy/failover decisions.

Rationale:
- Prevents mixing responsibilities and duplicated implementations.

### P0.6 - OpenCode Stability (Accepted)

Decision:
- All hygiene and refactor work must be done in small batches.
- Avoid commands that print thousands of paths.

Rationale:
- Prevents "invalid... retrying" loops in OpenCode due to large outputs.

### P0.7 - Ignore Generated Strategies (Accepted)

Decision:
- Ignore `docs/strategies/synth_*/`.

Rationale:
- These are generated dumps (often 10s of thousands of files) and not source-of-truth.

Implications:
- `.gitignore` adds `docs/strategies/synth_*/`.

### P0.8 - Ignore Additional Local Venvs (Accepted)

Decision:
- Ignore additional local virtualenv directories:
  - `.venv-playwright/`
  - `.venv-voice/`
  - `.venv_py311/`

Rationale:
- These are local dev envs and should never be tracked.

Implications:
- `.gitignore` includes these directories.

### P0.9 - Schema Draft Policy (Accepted)

Decision:
- Runtime strict validation in the Python kernel continues to use Draft7 JSON
  schema for comm envelopes.
- Payload contracts may use 2020-12 when they are primarily validated via the
  contracts tooling.

Rationale:
- `core/comm/validate.py` uses `jsonschema.Draft7Validator` for envelope checks.
- Several existing contracts already use 2020-12.

Implications:
- Do not switch envelope schemas to 2020-12 without updating runtime validation.
- Payload schemas should remain `additionalProperties: false` by default.

### P4.1 - Control-plane NATS Subject (Accepted)

Decision:
- Mesh and Swarm control-plane messages publish on the general subject
  `aas.events` initially.

Rationale:
- Avoids adding additional bridges/sinks during the MVP.

Implications:
- Distinguish control-plane traffic by envelope `kind` and `topic`.
- Subject split to `aas.mesh` / `aas.swarm` remains available as a later step.

### M0.1 - Memory Layer Tiers (Proposed)

Decision:
- Add a memory layer with explicit tiers:
  - Tier 0: local context buffer (ephemeral)
  - Tier 1: hive shared memory (durable; outbox-backed)
  - Tier 2: swarm shared memory (best-effort)

Rationale:
- Agents need contextual recall.
- Orchestrations need a shared blackboard.
- Hive reliability primitives (outbox/ack/dedupe) can provide durability.

Implications:
- Define payload contracts and envelope conventions for memory operations.
- Decide provider ownership (core vs plugin vs hive module).

### M0.2 - Memory Provider Topology (Proposed)

Decision:
- MVP uses one durable memory provider per hive (Tier 1).
- Providers advertise memory capabilities via mesh:
  - `memory.store@1.0.0`
  - `memory.query@1.0.0`

Rationale:
- Keeps shared state durable without requiring global consensus.

Implications:
- Router selection order is local -> swarm -> mesh.
- Phase 4 needs a capability advertisement path for memory providers.

### M0.3 - Memory Removal (Proposed)

Decision:
- Prefer TTL-based expiry for most items.
- Support explicit delete for immediate removal where needed.

Rationale:
- TTL keeps the model simple for ephemeral caches.
- Delete is necessary for immediate cleanup and privacy-driven removal.

Implications:
- Add `memory.delete.v1` topic and `MemoryDelete` payload contract.

### M0.4 - Tier 2 Derived Global Memory (Proposed)

Decision:
- Tier 2 global memory is derived from Tier 1 events (`memory.upsert.v1`, `memory.delete.v1`).
- Replication is allowlist-driven (scopes/namespaces).
- Global memory is best-effort and can be absent.

Rationale:
- Enables cross-hive coordination and recall without adding consensus.

Implications:
- Add provenance fields (`origin*`) to memory items.
- Define routing semantics for `scope=global` queries.

### M0.5 - Replication Policy Contract (Proposed)

Decision:
- Replication eligibility is governed by a versioned policy payload:
  - `MemoryReplicationPolicy` (`memory.replication.policy.v1`)

Rationale:
- Allows changing replication rules without code changes.

Implications:
- Tier 2 replicators must load policy from config or from the comm bus.

### M3.6.1 - Semantic Memory Optionality (Proposed)

Decision:
- Semantic search is optional.
- Upsert/query/delete must function when embeddings are disabled or offline.

Rationale:
- Prevents semantic infrastructure from becoming a single point of failure.

Implications:
- Providers return empty results or `not_supported` rather than failing base operations.

### M3.6.2 - Embedding Config Contract (Proposed)

Decision:
- Use a versioned configuration payload to select embedding providers.

Rationale:
- Makes embedding behavior explicit and testable.

Implications:
- Introduce `MemoryEmbeddingConfig` and related control-plane topic.

### M3.5.1 - Ingestion Policy Contract (Proposed)

Decision:
- Memory ingestion behavior is governed by a `MemoryIngestionPolicy`.

Rationale:
- Prevents uncontrolled ingestion and allows domain-specific gating.

Implications:
- Providers load policy from local config by default.
- Optional distribution via `memory.ingestion.policy.v1` control-plane events.

### M3.5.2 - Consolidation Jobs (Proposed)

Decision:
- Consolidation jobs are allowed, but must be policy-driven and conservative.
- Default behavior produces summary keys and does not delete originals.

Rationale:
- Reduces context-window pressure without losing auditability.

Implications:
- Introduce `MemoryConsolidationPolicy` and `MemoryConsolidate*` contracts.
- Providers must apply safety filters (no secrets) during consolidation.

### A0.1 - Gradual Self-* Autonomy (Proposed)

Decision:
- Implement self-* capabilities gradually:
  1) monitor and recommend
  2) automate safe, reversible interventions
  3) expand autonomy only after metrics prove stability

Rationale:
- Prevents emergent behavior from causing outages.

Implications:
- Interventions must be bounded and rollbackable.
- Policy/config changes require explicit audit entries.

### A1.1 - Bounded AutoML (Proposed)

Decision:
- Treat "AI builds AI" as a bounded orchestration pipeline:
  - explicit objectives
  - explicit compute budgets
  - evaluation gates
  - recommendation-only promotions by default

Rationale:
- Prevents runaway experimentation and unsafe deployments.

Implications:
- Require model registry + lineage + model cards.
- Training/eval jobs must not starve interactive inference lanes.

### A1.2 - MAX vs LITE Personalization (Proposed)

Decision:
- Default to LITE personalization first.
- Use MAX only with explicit justification and governance readiness.

Rationale:
- LITE provides quick iteration and lower risk.

Implications:
- Require eval suites and promotion gates for both.
- Require lineage and model cards before any production promotion.

### O0.1 - Resource-Aware Routing (Proposed)

Decision:
- Resource-aware routing is permitted.
- It must be policy-driven and auditable.
- CPU-only mode must exist for debugging and safe fallback.

Rationale:
- Prevents performance tuning from creating irreproducible behavior.

Implications:
- Introduce `ResourceSnapshot`, `ResourceRoutingPolicy`, `ResourceRoutingDecision`.
- Log routing decisions as control-plane events.

### O0.2 - Config Snapshot and Drift Signals (Proposed)

Decision:
- Emit a `ConfigSnapshot` on startup.
- Emit `DriftSignal` events when config deviates from baseline.

Rationale:
- Detects config drift early before it becomes a production incident.

Implications:
- Add ops topics:
  - `ops.config.snapshot.v1`
  - `ops.drift.signal.v1`

### O0.3 - Ops Intervention Commands (Proposed)

Decision:
- Express automated interventions as explicit commands and results.
- Default to `dryRun=true`.

Rationale:
- Keeps interventions auditable and reversible.

Implications:
- Add ops topics:
  - `ops.intervention.v1`
  - `ops.intervention.result.v1`

### O0.4 - Weekly Narrative Digest (Proposed)

Decision:
- Produce a weekly narrative digest as a contract payload.

Rationale:
- Reduces dashboard fatigue and turns signals into actions.

Implications:
- Add ops topic:
  - `ops.weekly.digest.v1`

### B0.1 - Contract-Driven Scaffolding (Proposed)

Decision:
- Builder outputs are explicit and auditable.
- Default to `plan_only` / `dryRun` modes.

Rationale:
- Prevents runaway codegen and reduces integration risk.

Implications:
- Use `AppSpec` and `AppGenerateRequest/Result`.
- Treat test workers as first-class QA providers.

### U0.1 - Persona System Boundaries (Proposed)

Decision:
- Allow a persona/fascia system for UX.
- Personas are filtered through safety boundaries and cannot override policy.

Rationale:
- Improves usability while preserving safety and consistency.

Implications:
- Represent persona changes as explicit directives (contract + envelope).
- Store selected fascia/blend in scoped memory (session/task), not global by default.
