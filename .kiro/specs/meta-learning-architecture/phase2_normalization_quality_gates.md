# Phase 2 Normalization and Quality Gates

This document defines normalization steps and quality gates for Phase 2 data streams.

## Global Normalization Rules

- Enforce schema versioning (`version` field required).
- Normalize timestamps to ISO-8601 UTC.
- Deduplicate events by `event_id` and `input_hash`.
- Validate required fields and reject malformed payloads.
- Enforce retention policies and PII redaction where applicable.

Quality Gate Criteria (generic):
- Completeness >= 98% for required fields.
- Duplicate rate <= 1%.
- Integrity: hash verification pass rate >= 99.9%.

---

## 16.04 Game Automation Foundations: Normalization & Quality Gates

- Normalize action types, entity ids, and lifecycle states.
- Gate: action schema conformance >= 99%.
- Gate: missing observation fields <= 2%.

## 17.04 UI/Window Capture & Perception: Normalization & Quality Gates

- Normalize frame sizes, color formats, and OCR text encoding.
- Gate: frame capture gap <= 5% per session.
- Gate: OCR confidence average >= 0.85.

## 18.04 Input Control & Replay: Normalization & Quality Gates

- Normalize input event timing and device codes.
- Gate: input sequence order preserved (0 out-of-order events).
- Gate: replay determinism hash match >= 95%.

## 19.04 State Representation & Feature Store: Normalization & Quality Gates

- Normalize feature names and units.
- Gate: feature completeness >= 95% for required signals.
- Gate: feature freshness <= 1s (p95).

## 20.04 Demonstration Capture (Human-in-loop): Normalization & Quality Gates

- Normalize session metadata and input events.
- Gate: missing critical events <= 1%.
- Gate: consent flag present in 100% of sessions.

## 21.04 Demonstration Labeling & Annotation: Normalization & Quality Gates

- Normalize label taxonomy ids and annotation spans.
- Gate: invalid labels <= 1%.
- Gate: QA pass rate >= 98%.

## 22.04 Dataset Versioning & Lineage: Normalization & Quality Gates

- Normalize manifest fields, hashes, and version tags.
- Gate: lineage completeness = 100% for released datasets.
- Gate: reproducible build hash match >= 99%.

## 23.04 Imitation Model Baselines: Normalization & Quality Gates

- Normalize config keys and metric names.
- Gate: run artifacts include config + metrics + hash (100%).
- Gate: missing checkpoints = 0 for successful runs.

## 24.04 Imitation Training Pipeline: Normalization & Quality Gates

- Normalize stage outputs and artifact metadata.
- Gate: stage success >= 95% across batch runs.
- Gate: artifact integrity checks >= 99.9%.

## 25.04 Sequence Modeling & Attention: Normalization & Quality Gates

- Normalize sequence lengths and padding conventions.
- Gate: max truncation rate <= 10%.
- Gate: attention config validation pass = 100%.

## 26.04 Action Space Modeling: Normalization & Quality Gates

- Normalize action parameters and ranges.
- Gate: invalid action rate <= 1%.
- Gate: action taxonomy coverage >= 95%.

## 27.04 Reward Modeling from Demos: Normalization & Quality Gates

- Normalize preference pair schema and label encoding.
- Gate: inconsistent preferences <= 3%.
- Gate: labeler agreement >= 0.75.

## 28.04 Policy Evaluation & Offline Metrics: Normalization & Quality Gates

- Normalize metric definitions and dataset ids.
- Gate: metric computation errors = 0.
- Gate: eval report completeness = 100%.

## 29.04 Safety & Constraint Enforcement: Normalization & Quality Gates

- Normalize constraint rule ids and severity levels.
- Gate: unclassified violations = 0.
- Gate: constraint evaluation latency <= 20 ms (p95).

## 30.04 Sim-to-Real Calibration: Normalization & Quality Gates

- Normalize sim parameter units and ranges.
- Gate: parameter out-of-range rate <= 1%.
- Gate: calibration score stability within 10%.

## 31.04 Active Learning & Failure Mining: Normalization & Quality Gates

- Normalize failure categories and priority scores.
- Gate: false positive failure rate <= 5%.
- Gate: sampling policy applied in 100% of runs.

## 32.04 Agent Sandbox & Rollback: Normalization & Quality Gates

- Normalize snapshot metadata and size accounting.
- Gate: snapshot integrity pass = 100%.
- Gate: rollback success >= 99%.

## 33.04 Human Review & Approval UX: Normalization & Quality Gates

- Normalize decision labels and review timestamps.
- Gate: decision latency <= 5 minutes (p95).
- Gate: missing reviewer id = 0.

## 34.04 Behavior Cloning Improvement: Normalization & Quality Gates

- Normalize augmentation configs and loss identifiers.
- Gate: baseline comparison metrics present = 100%.
- Gate: regression detection triggers for >5% drop.

## 35.04 Hierarchical Skills & Options: Normalization & Quality Gates

- Normalize skill ids and option hierarchies.
- Gate: skill definition completeness = 100%.
- Gate: skill execution error rate <= 5%.

## 36.04 Curriculum Learning: Normalization & Quality Gates

- Normalize stage ids and progression rules.
- Gate: stage transition validity = 100%.
- Gate: regression rate <= 5%.

## 37.04 Multi-Agent Coordination: Normalization & Quality Gates

- Normalize message types and shared state versions.
- Gate: shared state consistency >= 95%.
- Gate: conflict resolution time <= 30 seconds.

## 38.04 Task Planning & Goal Decomposition: Normalization & Quality Gates

- Normalize goal and task ids.
- Gate: plan DAG validity = 100%.
- Gate: replans per episode <= 2 (avg).

## 39.04 Memory & Context Retrieval: Normalization & Quality Gates

- Normalize memory embeddings and metadata tags.
- Gate: retrieval precision >= 0.8.
- Gate: memory hit rate >= 70%.

## 40.04 Deployment & Runtime Orchestration: Normalization & Quality Gates

- Normalize service ids and deployment version tags.
- Gate: health checks present = 100%.
- Gate: deployment failure rate <= 5%.
