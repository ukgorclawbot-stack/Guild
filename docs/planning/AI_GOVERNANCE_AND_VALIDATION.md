# Governance and Validation (Draft)

This doc defines governance rules and validation gates for AAS AI subsystems.

It applies to:
- comm envelopes and contract payloads
- memory policies (ingestion/replication/consolidation)
- model selection and upgrades
- optional AutoML/personalized LLM tracks

Goal:
- stability over time (drift prevention)
- auditable change management
- safe, reversible operations

## Governance artifacts

### 1) Model cards (planned)

Each promoted model should have a model card that records:
- model id / version
- intended use
- known limitations
- safety considerations
- evaluation results summary

### 2) Lineage tracking (planned)

For anything trained/fine-tuned:
- parent model id
- dataset ids + versions
- training config + code hash
- timestamps

### 3) Policy governance

Policies are first-class contracts:
- `MemoryIngestionPolicy`
- `MemoryReplicationPolicy`
- `MemoryConsolidationPolicy`
- `ResourceRoutingPolicy`

Rules:
- policies must be versioned and auditable
- local config is authoritative by default
- distributed policy messages are optional and must be explicitly enabled

### 4) Decision logging

When a change affects behavior, record an explicit decision:
- use `docs/planning/DECISIONS.md` (planning)
- persist runtime decisions into Tier 1 memory under `decisions/*`

## Validation gates

### A) Contract validation

Gates:
- new/changed schema must have an example payload
- envelope wrappers must validate against `EventEnvelope` (when used)

Tooling:
- use `contracts checkfile` style validation to avoid cross-file `$ref` issues

### B) Safety validation

Gates:
- memory namespaces and key prefixes respect deny lists
- no secrets written to shared memory

### C) Security validation

Gates:
- dependency audit before release
- static scans for risky changes (network/file IO)

### D) Behavior validation (drift prevention)

Gates:
- golden prompt/test suite for model upgrades
- regression checks on:
  - tool-calling format
  - envelope fields
  - policy adherence

## Human oversight

Default posture:
- recommend changes first
- automate only safe, reversible interventions
- require explicit approval for promotions (models, major policies)

## Acceptance (Planning)

- Any behavior-changing config/policy has an audit trail.
- Model upgrades require eval comparison.
- Policies cannot override safety boundaries.
