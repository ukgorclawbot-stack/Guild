# Phase 2 Data Capture Pipelines

This document defines the capture and ingestion pipelines (raw data + audit trail) for Phase 2 epics.

## Global Pipeline Stages

1. Capture source emits raw events or artifacts.
2. Ingestion endpoint accepts batched or streaming events.
3. Raw store persists immutable inputs (object storage or append-only log).
4. Audit log records who/what/when with hashes for integrity.

Audit log fields:
- `event_id`, `ts`, `source`, `actor`, `input_hash`, `session_id`, `run_id`, `status`.

---

## 16.03 Game Automation Foundations: Data Capture Pipeline

- Capture sources: environment state snapshots, action traces, agent lifecycle transitions.
- Ingestion: `POST /automation/events` or message bus topic `automation.events`.
- Raw store: `raw/automation/episodes/{episode_id}/...`.
- Audit: append for every action and transition.

## 17.03 UI/Window Capture & Perception: Data Capture Pipeline

- Capture sources: window list, frames, OCR outputs, perception annotations.
- Ingestion: `frame_stream` topic + `ocr_results` topic.
- Raw store: `raw/capture/frames/{window_id}/{ts}.png` and `raw/ocr/{ts}.json`.
- Audit: frame count, dropped frames, capture latency.

## 18.03 Input Control & Replay: Data Capture Pipeline

- Capture sources: input event streams, timing info, replay sessions.
- Ingestion: `input.events` and `replay.sessions` topics.
- Raw store: `raw/input/sequences/{sequence_id}.jsonl`.
- Audit: input injection source + deterministic replay hashes.

## 19.03 State Representation & Feature Store: Data Capture Pipeline

- Capture sources: feature write requests, embeddings, state snapshots.
- Ingestion: `feature.write` API + batch loader.
- Raw store: `raw/features/{entity_id}/{ts}.json`.
- Audit: feature freshness and missing-feature counts.

## 20.03 Demonstration Capture (Human-in-loop): Data Capture Pipeline

- Capture sources: operator sessions, inputs, screen frames, metadata.
- Ingestion: `demo.capture` streaming endpoint.
- Raw store: `raw/demos/{demo_id}/events.jsonl`.
- Audit: consent flag + operator id + session health.

## 21.03 Demonstration Labeling & Annotation: Data Capture Pipeline

- Capture sources: annotation events, label taxonomy updates, QA reviews.
- Ingestion: `annotation.events` topic.
- Raw store: `raw/annotations/{dataset_id}/{ts}.jsonl`.
- Audit: reviewer ids + versioned label taxonomy.

## 22.03 Dataset Versioning & Lineage: Data Capture Pipeline

- Capture sources: dataset build metadata, lineage edges, hashes.
- Ingestion: `dataset.build` API.
- Raw store: `raw/datasets/manifests/{dataset_id}/{version}.json`.
- Audit: builder id + input hash chain.

## 23.03 Imitation Model Baselines: Data Capture Pipeline

- Capture sources: training runs, configs, checkpoints, eval metrics.
- Ingestion: `model.runs` API.
- Raw store: `raw/models/{model_id}/runs/{run_id}.json`.
- Audit: model artifact hashes + reproducibility seeds.

## 24.03 Imitation Training Pipeline: Data Capture Pipeline

- Capture sources: pipeline run events, stage outputs, artifacts.
- Ingestion: `pipeline.events` topic.
- Raw store: `raw/pipelines/{run_id}/events.jsonl`.
- Audit: stage retries + failure reasons.

## 25.03 Sequence Modeling & Attention: Data Capture Pipeline

- Capture sources: sequence datasets, attention configs, eval results.
- Ingestion: `sequence.data` loader.
- Raw store: `raw/sequence/{dataset_id}/samples.jsonl`.
- Audit: sequence length distribution and truncation rate.

## 26.03 Action Space Modeling: Data Capture Pipeline

- Capture sources: action definitions, validation results.
- Ingestion: `action.schema` API.
- Raw store: `raw/action_space/{version}/actions.json`.
- Audit: invalid action counts and schema changes.

## 27.03 Reward Modeling from Demos: Data Capture Pipeline

- Capture sources: preference pairs, reward scores.
- Ingestion: `reward.preferences` API.
- Raw store: `raw/reward/preferences/{batch_id}.jsonl`.
- Audit: labeler id + disagreement rate.

## 28.03 Policy Evaluation & Offline Metrics: Data Capture Pipeline

- Capture sources: offline eval runs, metric outputs.
- Ingestion: `eval.offline` API.
- Raw store: `raw/eval/{model_id}/{run_id}.json`.
- Audit: metric version and dataset version.

## 29.03 Safety & Constraint Enforcement: Data Capture Pipeline

- Capture sources: constraint evaluations, violations.
- Ingestion: `safety.events` topic.
- Raw store: `raw/safety/violations/{date}.jsonl`.
- Audit: severity counts + action context hash.

## 30.03 Sim-to-Real Calibration: Data Capture Pipeline

- Capture sources: sim parameters, calibration runs, transfer benchmarks.
- Ingestion: `sim.calibration` API.
- Raw store: `raw/sim/calibration/{cal_id}.json`.
- Audit: parameter diffs and outcome scores.

## 31.03 Active Learning & Failure Mining: Data Capture Pipeline

- Capture sources: failure cases, sampling decisions.
- Ingestion: `failure.mining` topic.
- Raw store: `raw/failure/{run_id}.jsonl`.
- Audit: sampling policy version + discovery rates.

## 32.03 Agent Sandbox & Rollback: Data Capture Pipeline

- Capture sources: snapshots, rollback requests, sandbox events.
- Ingestion: `sandbox.events` API.
- Raw store: `raw/sandbox/{sandbox_id}/events.jsonl`.
- Audit: snapshot hashes + rollback outcomes.

## 33.03 Human Review & Approval UX: Data Capture Pipeline

- Capture sources: review queue items, decisions, comments.
- Ingestion: `review.events` topic.
- Raw store: `raw/review/{queue_id}/events.jsonl`.
- Audit: reviewer id + decision latency.

## 34.03 Behavior Cloning Improvement: Data Capture Pipeline

- Capture sources: augmentation configs, loss variants, eval deltas.
- Ingestion: `bc.improvement` API.
- Raw store: `raw/bc/{variant_id}/runs.jsonl`.
- Audit: baseline comparison metrics.

## 35.03 Hierarchical Skills & Options: Data Capture Pipeline

- Capture sources: skill library changes, execution traces.
- Ingestion: `skills.events` topic.
- Raw store: `raw/skills/{skill_id}/events.jsonl`.
- Audit: skill reuse frequency.

## 36.03 Curriculum Learning: Data Capture Pipeline

- Capture sources: stage transitions, progression outcomes.
- Ingestion: `curriculum.events` API.
- Raw store: `raw/curriculum/{curriculum_id}/events.jsonl`.
- Audit: stage completion rates.

## 37.03 Multi-Agent Coordination: Data Capture Pipeline

- Capture sources: coordination messages, shared state snapshots.
- Ingestion: `coordination.bus` topic.
- Raw store: `raw/coordination/{session_id}/events.jsonl`.
- Audit: conflict counts + resolution time.

## 38.03 Task Planning & Goal Decomposition: Data Capture Pipeline

- Capture sources: plans, task graphs, replans.
- Ingestion: `planning.events` API.
- Raw store: `raw/planning/{plan_id}/events.jsonl`.
- Audit: plan success vs failures.

## 39.03 Memory & Context Retrieval: Data Capture Pipeline

- Capture sources: memory writes, retrieval queries, context bundles.
- Ingestion: `memory.events` topic.
- Raw store: `raw/memory/{memory_id}/events.jsonl`.
- Audit: retrieval hit/miss counts.

## 40.03 Deployment & Runtime Orchestration: Data Capture Pipeline

- Capture sources: deployments, health checks, incidents.
- Ingestion: `runtime.events` API.
- Raw store: `raw/runtime/{service}/events.jsonl`.
- Audit: deployment outcomes and rollback triggers.
