# Phase 2 Core Interfaces and Schemas

This document defines the core interfaces and data schemas for Phase 2 (Game Automation + Imitation Advancement).

## Global Conventions

All services should accept and emit an event envelope with consistent metadata.

```json
{
  "id": "evt_123",
  "ts": "2026-02-04T02:20:00Z",
  "session_id": "sess_001",
  "run_id": "run_001",
  "source": "capture|perception|input|trainer|eval",
  "version": "v1",
  "payload": {}
}
```

Common fields:
- `id`: unique event id (string)
- `ts`: ISO-8601 UTC timestamp (string)
- `session_id`: operator or agent session id
- `run_id`: pipeline run id
- `source`: component name
- `version`: schema version

---

## 16.02 Game Automation Foundations: Core Interfaces & Schemas

Interfaces:
- `AutomationOrchestrator`: start/stop episodes, route actions to input system.
- `EnvironmentModel`: describe entities, actions, observations.
- `AgentLifecycle`: state machine transitions (init -> ready -> running -> paused -> stopped).

Schemas:
```json
{
  "episode": {"episode_id": "ep_001", "goal": "string", "status": "running"},
  "entity": {"entity_id": "ent_001", "type": "npc|object|ui", "state": {}},
  "observation": {"obs_id": "obs_001", "entities": [], "features": {}},
  "action": {"action_id": "act_001", "type": "click|key|macro", "params": {}}
}
```

---

## 17.02 UI/Window Capture & Perception: Core Interfaces & Schemas

Interfaces:
- `WindowDiscoveryService`: enumerate windows, select target.
- `FrameCaptureService`: capture frames with timestamps.
- `OCRService`: text extraction with confidence.
- `PerceptionService`: lightweight visual annotations.

Schemas:
```json
{
  "window": {"window_id": "win_001", "title": "string", "bounds": [0, 0, 1920, 1080]},
  "frame": {"frame_id": "frm_001", "window_id": "win_001", "ts": "...", "format": "png"},
  "ocr": {"frame_id": "frm_001", "text": "string", "confidence": 0.94},
  "annotation": {"label": "button", "bbox": [x, y, w, h], "confidence": 0.9}
}
```

---

## 18.02 Input Control & Replay: Core Interfaces & Schemas

Interfaces:
- `InputInjector`: inject key/mouse events with timing.
- `InputRecorder`: capture input streams.
- `ReplayController`: deterministic playback.
- `TimingController`: jitter compensation and pacing.

Schemas:
```json
{
  "input_event": {"type": "key|mouse", "code": "A", "state": "down", "ts": 123456},
  "input_sequence": {"sequence_id": "seq_001", "events": []},
  "replay_session": {"replay_id": "rep_001", "sequence_id": "seq_001", "status": "running"}
}
```

---

## 19.02 State Representation & Feature Store: Core Interfaces & Schemas

Interfaces:
- `FeatureRegistry`: register features and metadata.
- `FeatureWriter`: write online/offline feature records.
- `FeatureReader`: read by entity/time.
- `EmbeddingService`: produce state embeddings.

Schemas:
```json
{
  "feature_def": {"name": "hp", "dtype": "float", "entity": "player"},
  "feature_record": {"entity_id": "ent_001", "ts": "...", "features": {"hp": 97.5}},
  "embedding": {"entity_id": "ent_001", "vector": [0.1, 0.2, 0.3]}
}
```

---

## 20.02 Demonstration Capture (Human-in-loop): Core Interfaces & Schemas

Interfaces:
- `DemoRecorder`: start/stop capture sessions.
- `SessionManager`: session metadata and retention.
- `ConsentManager`: consent + audit logging.

Schemas:
```json
{
  "demo_session": {"demo_id": "demo_001", "operator": "user", "status": "active"},
  "demo_event": {"ts": "...", "input": {}, "frame_id": "frm_001", "state_ref": "obs_001"},
  "audit_entry": {"action": "consent_granted", "by": "user", "ts": "..."}
}
```

---

## 21.02 Demonstration Labeling & Annotation: Core Interfaces & Schemas

Interfaces:
- `AnnotationService`: create/update annotations.
- `LabelTaxonomyService`: label definitions and versions.
- `QAService`: sampling and approval.

Schemas:
```json
{
  "label": {"label_id": "lbl_001", "name": "attack", "version": "v1"},
  "annotation": {"anno_id": "ann_001", "demo_event": "evt_123", "label_id": "lbl_001"},
  "qa_result": {"anno_id": "ann_001", "status": "pass", "reviewer": "qa_user"}
}
```

---

## 22.02 Dataset Versioning & Lineage: Core Interfaces & Schemas

Interfaces:
- `DatasetRegistry`: register datasets and versions.
- `DatasetBuilder`: build from inputs and parameters.
- `LineageGraph`: track dependencies.

Schemas:
```json
{
  "dataset_manifest": {"dataset_id": "ds_001", "version": "1.0.0", "hash": "sha256..."},
  "lineage_edge": {"from": "raw_001", "to": "ds_001", "type": "transform"},
  "build_params": {"filters": {}, "split": {"train": 0.8, "val": 0.2}}
}
```

---

## 23.02 Imitation Model Baselines: Core Interfaces & Schemas

Interfaces:
- `ModelSpecRegistry`: baseline configurations.
- `TrainingRunStore`: track training runs.
- `InferenceEndpoint`: inference contract.

Schemas:
```json
{
  "model_config": {"model_id": "bc_v1", "arch": "mlp", "inputs": ["features"], "outputs": ["actions"]},
  "model_artifact": {"model_id": "bc_v1", "uri": "s3://...", "hash": "sha256..."},
  "eval_result": {"model_id": "bc_v1", "success_rate": 0.62}
}
```

---

## 24.02 Imitation Training Pipeline: Core Interfaces & Schemas

Interfaces:
- `PipelineOrchestrator`: orchestrate stages.
- `StageRunner`: run train/eval steps.
- `ArtifactStore`: store checkpoints and metrics.

Schemas:
```json
{
  "pipeline_run": {"run_id": "run_001", "status": "running", "stages": []},
  "stage_result": {"stage": "train", "metrics": {"loss": 0.12}},
  "artifact": {"type": "checkpoint", "uri": "s3://...", "hash": "sha256..."}
}
```

---

## 25.02 Sequence Modeling & Attention: Core Interfaces & Schemas

Interfaces:
- `SequenceDataset`: windowed sequences for training.
- `SequenceModelSpec`: attention configuration.

Schemas:
```json
{
  "sequence_sample": {"seq_id": "s_001", "inputs": [], "targets": []},
  "attention_config": {"context": 128, "heads": 8, "dropout": 0.1}
}
```

---

## 26.02 Action Space Modeling: Core Interfaces & Schemas

Interfaces:
- `ActionSchemaRegistry`: register action definitions.
- `ActionValidator`: check legality and constraints.

Schemas:
```json
{
  "action_def": {"name": "click", "params": {"x": "int", "y": "int"}},
  "action_instance": {"name": "click", "params": {"x": 100, "y": 200}},
  "validation": {"action": "click", "valid": true, "reason": ""}
}
```

---

## 27.02 Reward Modeling from Demos: Core Interfaces & Schemas

Interfaces:
- `PreferenceCollector`: collect pairwise preferences.
- `RewardModelService`: score trajectories.

Schemas:
```json
{
  "preference_pair": {"a": "traj_001", "b": "traj_002", "preferred": "a"},
  "reward_score": {"traj_id": "traj_001", "score": 0.73}
}
```

---

## 28.02 Policy Evaluation & Offline Metrics: Core Interfaces & Schemas

Interfaces:
- `OfflineEvaluator`: compute metrics.
- `MetricRegistry`: standard metric definitions.
- `ReportGenerator`: produce evaluation reports.

Schemas:
```json
{
  "metric_result": {"name": "success_rate", "value": 0.65},
  "eval_report": {"model_id": "bc_v1", "metrics": [], "ts": "..."}
}
```

---

## 29.02 Safety & Constraint Enforcement: Core Interfaces & Schemas

Interfaces:
- `ConstraintEngine`: evaluate actions against rules.
- `SafetyMonitor`: emit violations.

Schemas:
```json
{
  "constraint_rule": {"rule_id": "r1", "expression": "no_click_outside"},
  "violation": {"rule_id": "r1", "action_id": "act_001", "severity": "high"}
}
```

---

## 30.02 Sim-to-Real Calibration: Core Interfaces & Schemas

Interfaces:
- `CalibrationService`: run calibration jobs.
- `SimConfigRegistry`: store sim parameter sets.

Schemas:
```json
{
  "calibration_run": {"cal_id": "cal_001", "params": {}, "score": 0.85},
  "transfer_benchmark": {"task": "nav", "sim_score": 0.7, "real_score": 0.6}
}
```

---

## 31.02 Active Learning & Failure Mining: Core Interfaces & Schemas

Interfaces:
- `FailureDetector`: find failing trajectories.
- `SamplePrioritizer`: rank samples for labeling.

Schemas:
```json
{
  "failure_case": {"traj_id": "traj_001", "reason": "timeout"},
  "priority_sample": {"sample_id": "s_001", "priority": 0.93}
}
```

---

## 32.02 Agent Sandbox & Rollback: Core Interfaces & Schemas

Interfaces:
- `SandboxManager`: create/teardown sandboxes.
- `SnapshotService`: snapshot/restore.

Schemas:
```json
{
  "snapshot": {"snapshot_id": "snap_001", "created_at": "...", "size_mb": 120},
  "rollback_request": {"snapshot_id": "snap_001", "reason": "safety_violation"}
}
```

---

## 33.02 Human Review & Approval UX: Core Interfaces & Schemas

Interfaces:
- `ReviewQueue`: enqueue items for review.
- `ApprovalService`: record decisions.

Schemas:
```json
{
  "review_item": {"item_id": "rev_001", "type": "action", "payload_ref": "evt_123"},
  "decision": {"item_id": "rev_001", "decision": "approve", "reviewer": "user"}
}
```

---

## 34.02 Behavior Cloning Improvement: Core Interfaces & Schemas

Interfaces:
- `AugmentationService`: apply augmentations.
- `LossRegistry`: register loss variants.

Schemas:
```json
{
  "augmentation_spec": {"type": "noise", "params": {"std": 0.02}},
  "bc_variant": {"variant_id": "bc_aug_v1", "loss": "focal", "augmentations": []}
}
```

---

## 35.02 Hierarchical Skills & Options: Core Interfaces & Schemas

Interfaces:
- `SkillRegistry`: define skills.
- `OptionPolicy`: select skills.

Schemas:
```json
{
  "skill_def": {"skill_id": "sk_001", "name": "open_menu", "inputs": []},
  "skill_execution": {"skill_id": "sk_001", "status": "running"}
}
```

---

## 36.02 Curriculum Learning: Core Interfaces & Schemas

Interfaces:
- `CurriculumPlanner`: stage sequences.
- `StageGate`: validate progression.

Schemas:
```json
{
  "curriculum_stage": {"stage_id": "stg_1", "difficulty": 1},
  "progress_record": {"agent_id": "ag_001", "stage_id": "stg_1", "status": "passed"}
}
```

---

## 37.02 Multi-Agent Coordination: Core Interfaces & Schemas

Interfaces:
- `CoordinationBus`: message exchange.
- `SharedStateStore`: shared context snapshots.

Schemas:
```json
{
  "agent_message": {"from": "ag_1", "to": "ag_2", "type": "handoff", "payload": {}},
  "shared_state": {"version": 3, "data": {}}
}
```

---

## 38.02 Task Planning & Goal Decomposition: Core Interfaces & Schemas

Interfaces:
- `PlannerService`: create plans.
- `TaskGraphService`: manage task DAGs.

Schemas:
```json
{
  "goal": {"goal_id": "g_001", "description": "complete quest"},
  "task_node": {"task_id": "t_001", "deps": ["t_000"], "action": "click"},
  "plan": {"plan_id": "p_001", "tasks": []}
}
```

---

## 39.02 Memory & Context Retrieval: Core Interfaces & Schemas

Interfaces:
- `MemoryStore`: write/read memory items.
- `RetrievalService`: query and stitch context.

Schemas:
```json
{
  "memory_item": {"mem_id": "m_001", "ts": "...", "content": {}},
  "retrieval_query": {"query": "quest", "top_k": 5},
  "context_bundle": {"items": [], "summary": "string"}
}
```

---

## 40.02 Deployment & Runtime Orchestration: Core Interfaces & Schemas

Interfaces:
- `DeploymentManager`: deploy/rollback.
- `HealthCheckService`: readiness/liveness.
- `IncidentManager`: incident logging.

Schemas:
```json
{
  "deployment_spec": {"service": "trainer", "version": "1.0.0"},
  "health_status": {"service": "trainer", "status": "ok", "ts": "..."},
  "incident": {"incident_id": "inc_001", "severity": "medium", "details": "..."}
}
```
