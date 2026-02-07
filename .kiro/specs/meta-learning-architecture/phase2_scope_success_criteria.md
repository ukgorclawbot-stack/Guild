# Phase 2 Scope and Success Criteria

This document defines scope, KPIs, and acceptance criteria for Phase 2 (Game Automation + Imitation Advancement).

## 16.01 Game Automation Foundations: Scope & Success Criteria

Scope (in): core automation architecture, environment model, agent lifecycle state machine, baseline orchestration contracts.
Scope (out): game-specific tuning, model training details, production scaling.

Success metrics / KPIs:
- Automation success rate >= 85% on 20+ golden scenarios.
- Mean step latency <= 150 ms (p95 <= 300 ms).
- Environment model coverage >= 90% of required entities/actions for golden scenarios.

Acceptance criteria:
- Documented architecture diagram and lifecycle state machine.
- Environment model spec (entities, actions, observations) published.
- Risk register and failure modes list completed.
- Baseline integration plan with dependencies and test plan approved.

Evidence / artifacts:
- Architecture doc + lifecycle diagram.
- Environment model schema draft.
- KPI measurement plan.

## 17.01 UI/Window Capture & Perception: Scope & Success Criteria

Scope (in): window detection, capture, frame pipeline, OCR, basic visual perception hooks.
Scope (out): model training, long-term tracking, advanced scene understanding.

Success metrics / KPIs:
- Window detection accuracy >= 98% on validation set.
- Capture latency <= 100 ms (p95 <= 200 ms) at 10+ FPS.
- OCR word error rate <= 8% on HUD text samples.

Acceptance criteria:
- Window discovery + capture API documented.
- OCR output contract and confidence scoring defined.
- Sample dataset + benchmark harness defined.
- Known limitations documented.

Evidence / artifacts:
- Capture pipeline spec + benchmark plan.
- Validation dataset checklist.

## 18.01 Input Control & Replay: Scope & Success Criteria

Scope (in): input injection, timing control, deterministic replay, input recording format.
Scope (out): policy learning, complex multi-device orchestration.

Success metrics / KPIs:
- Input injection jitter <= 8 ms (p95 <= 15 ms).
- Deterministic replay success >= 95% over 50 runs.
- Input mismatch rate <= 1% vs recorded sequence.

Acceptance criteria:
- Input event schema and replay format defined.
- Timing control strategy documented.
- Safety constraints for destructive inputs defined.

Evidence / artifacts:
- Replay spec + timing guarantees.
- Determinism validation checklist.

## 19.01 State Representation & Feature Store: Scope & Success Criteria

Scope (in): state embedding schema, feature store access patterns, feature freshness policy.
Scope (out): training pipelines, advanced representation learning.

Success metrics / KPIs:
- Feature freshness <= 1 s for online features.
- Feature retrieval latency <= 50 ms (p95 <= 100 ms).
- Feature completeness >= 95% for required signals.

Acceptance criteria:
- State feature schema and naming conventions defined.
- Online/offline feature parity plan documented.
- Feature store API contracts published.

Evidence / artifacts:
- Feature schema doc.
- Freshness + latency measurement plan.

## 20.01 Demonstration Capture (Human-in-loop): Scope & Success Criteria

Scope (in): operator capture tool, event stream format, timestamp alignment, consent/audit logging.
Scope (out): annotation tooling, dataset versioning.

Success metrics / KPIs:
- Event capture completeness >= 99% (no missing critical inputs).
- Timestamp alignment error <= 50 ms.
- Operator session failure rate <= 2%.

Acceptance criteria:
- Demonstration capture format specified (inputs, screen, metadata).
- Consent and audit logging requirements documented.
- Storage + privacy policy documented.

Evidence / artifacts:
- Capture schema and session checklist.
- Audit log format.

## 21.01 Demonstration Labeling & Annotation: Scope & Success Criteria

Scope (in): labeling taxonomy, annotation workflow, QA checks, inter-annotator agreement.
Scope (out): model training pipelines.

Success metrics / KPIs:
- Inter-annotator agreement (Cohen's kappa) >= 0.75.
- Annotation error rate <= 2% on QA sample.
- Throughput >= 60 minutes of footage per annotator per day.

Acceptance criteria:
- Label taxonomy and guidelines published.
- QA sampling plan defined.
- Tooling requirements documented.

Evidence / artifacts:
- Annotation guide and QA checklist.

## 22.01 Dataset Versioning & Lineage: Scope & Success Criteria

Scope (in): dataset manifests, lineage metadata, reproducible builds, storage retention rules.
Scope (out): training infrastructure details.

Success metrics / KPIs:
- 100% datasets have lineage metadata and checksums.
- Rebuild reproducibility >= 99% for fixed inputs.
- Dataset build time <= 2 hours for baseline sets.

Acceptance criteria:
- Dataset manifest schema defined.
- Versioning policy (semantic + hash) documented.
- Lineage graph requirements documented.

Evidence / artifacts:
- Dataset manifest template.
- Reproducibility checklist.

## 23.01 Imitation Model Baselines: Scope & Success Criteria

Scope (in): baseline BC models, minimal eval suite, inference benchmarks.
Scope (out): advanced architectures and RL fine-tuning.

Success metrics / KPIs:
- Baseline task success >= 60% on golden scenarios.
- Inference latency <= 150 ms per step (p95 <= 250 ms).
- Training time <= 8 hours for baseline dataset.

Acceptance criteria:
- Baseline model spec documented.
- Evaluation protocol defined.
- Baseline results logged in registry.

Evidence / artifacts:
- Baseline config + metrics table.

## 24.01 Imitation Training Pipeline: Scope & Success Criteria

Scope (in): dataset ingestion, train/val split, training orchestration, reproducibility, artifact tracking.
Scope (out): production scaling, hyperparameter search automation.

Success metrics / KPIs:
- Pipeline success rate >= 95% across 10 runs.
- Reproducibility: same seed yields metrics within 2% variance.
- Artifact completeness: 100% runs log config + metrics + model hash.

Acceptance criteria:
- Training pipeline stages documented.
- Reproducibility and artifact tracking requirements defined.
- Failure-handling and rollback policy documented.

Evidence / artifacts:
- Pipeline checklist + artifact schema.

## 25.01 Sequence Modeling & Attention: Scope & Success Criteria

Scope (in): sequence model baseline, attention-based variants, evaluation against BC baseline.
Scope (out): advanced memory systems beyond fixed context.

Success metrics / KPIs:
- >= 10% relative improvement vs baseline BC on long-horizon tasks.
- Sequence perplexity improvement >= 15% over baseline.
- Latency overhead <= 25% vs baseline.

Acceptance criteria:
- Sequence model variants defined with configs.
- Evaluation plan and ablation matrix documented.

Evidence / artifacts:
- Baseline comparison plan.

## 26.01 Action Space Modeling: Scope & Success Criteria

Scope (in): action taxonomy, discrete/continuous action representation, invalid action handling.
Scope (out): advanced control policies.

Success metrics / KPIs:
- Invalid action rate <= 1% in evaluation.
- Per-action F1 >= 0.80 for common actions.
- Coverage of required actions >= 95%.

Acceptance criteria:
- Action schema documented (inputs, parameters, constraints).
- Validation rules for action legality documented.
- Mapping from UI events to actions defined.

Evidence / artifacts:
- Action taxonomy and legality checklist.

## 27.01 Reward Modeling from Demos: Scope & Success Criteria

Scope (in): preference data format, reward model baseline, evaluation metrics.
Scope (out): full RLHF deployment.

Success metrics / KPIs:
- Preference prediction accuracy >= 70% on held-out labels.
- Reward correlation with human ratings >= 0.6 (Spearman).
- Calibration error <= 0.1 on reliability curve.

Acceptance criteria:
- Preference data schema documented.
- Reward model baseline spec defined.
- Evaluation protocol and bias checks documented.

Evidence / artifacts:
- Reward model evaluation plan.

## 28.01 Policy Evaluation & Offline Metrics: Scope & Success Criteria

Scope (in): offline evaluation suite, safety metrics, uncertainty estimation.
Scope (out): online A/B testing.

Success metrics / KPIs:
- Offline metric correlation with online success >= 0.6.
- Confidence interval computation for key metrics.
- Evaluation runtime <= 1 hour per model.

Acceptance criteria:
- Offline metric catalog defined.
- Evaluation protocol documented with statistical tests.
- Report template defined.

Evidence / artifacts:
- Metric catalog and reporting template.

## 29.01 Safety & Constraint Enforcement: Scope & Success Criteria

Scope (in): constraints engine, policy guardrails, safety monitoring.
Scope (out): full compliance automation.

Success metrics / KPIs:
- Zero critical safety violations in test suite.
- Constraint enforcement latency <= 20 ms.
- False-positive block rate <= 3% on benign actions.

Acceptance criteria:
- Safety constraints catalog defined.
- Enforcement architecture documented.
- Incident response flow defined.

Evidence / artifacts:
- Safety policy doc + test plan.

## 30.01 Sim-to-Real Calibration: Scope & Success Criteria

Scope (in): calibration procedure, sim parameter tuning, transfer benchmarks.
Scope (out): game-specific high-fidelity simulators.

Success metrics / KPIs:
- Sim-to-real performance gap <= 15% on benchmark tasks.
- Calibration error <= 10% for key dynamics.
- Transfer success >= 70% on target environment.

Acceptance criteria:
- Calibration methodology documented.
- Benchmark tasks for transfer defined.
- Parameter tracking and audit logs defined.

Evidence / artifacts:
- Calibration playbook.

## 31.01 Active Learning & Failure Mining: Scope & Success Criteria

Scope (in): failure detection, sample prioritization, data selection policies.
Scope (out): advanced novelty detection research.

Success metrics / KPIs:
- Failure discovery rate >= 2x baseline random sampling.
- Labeling cost reduction >= 30% for same performance.
- Coverage of rare failures improved >= 50%.

Acceptance criteria:
- Failure taxonomy and triggers documented.
- Selection policy documented.
- Human review loop defined.

Evidence / artifacts:
- Failure mining workflow doc.

## 32.01 Agent Sandbox & Rollback: Scope & Success Criteria

Scope (in): sandbox runtime isolation, snapshot/rollback, test harness.
Scope (out): full production isolation guarantees.

Success metrics / KPIs:
- Rollback success rate >= 99%.
- Snapshot creation <= 5 seconds per save.
- Isolation breach rate = 0 in tests.

Acceptance criteria:
- Sandbox boundaries and permissions documented.
- Snapshot format and retention policy defined.
- Rollback verification tests defined.

Evidence / artifacts:
- Sandbox policy + rollback checklist.

## 33.01 Human Review & Approval UX: Scope & Success Criteria

Scope (in): review queue, approval workflow, audit trail, notification strategy.
Scope (out): full enterprise governance.

Success metrics / KPIs:
- Median review time <= 3 minutes per item.
- Reviewer accuracy >= 95% on QA cases.
- Override rate <= 10% for approved actions.

Acceptance criteria:
- Review workflow diagram documented.
- Audit log requirements documented.
- UX acceptance criteria defined (accessibility, latency).

Evidence / artifacts:
- Review workflow spec.

## 34.01 Behavior Cloning Improvement: Scope & Success Criteria

Scope (in): BC improvements (data augmentation, loss variants), evaluation.
Scope (out): advanced RL fine-tuning.

Success metrics / KPIs:
- >= 15% improvement vs baseline BC on generalization set.
- Failure rate reduction >= 25% on edge cases.
- Overfitting gap <= 5%.

Acceptance criteria:
- Improvement strategies documented.
- Evaluation plan with ablations defined.
- Baseline comparison criteria defined.

Evidence / artifacts:
- BC improvement plan.

## 35.01 Hierarchical Skills & Options: Scope & Success Criteria

Scope (in): skill library, option policies, skill discovery and reuse metrics.
Scope (out): full automated skill discovery.

Success metrics / KPIs:
- Skill reuse rate >= 50% across tasks.
- Planning success >= 80% with hierarchical policies.
- Skill execution failure <= 5%.

Acceptance criteria:
- Skill taxonomy and interface defined.
- Skill selection policy documented.
- Evaluation scenarios documented.

Evidence / artifacts:
- Skill library spec.

## 36.01 Curriculum Learning: Scope & Success Criteria

Scope (in): curriculum stages, progression policy, evaluation gates.
Scope (out): automated curriculum generation research.

Success metrics / KPIs:
- Time-to-competence reduction >= 30% vs no curriculum.
- Stage completion rate >= 90%.
- Regression rate <= 5% between stages.

Acceptance criteria:
- Curriculum stages and gates defined.
- Advancement criteria documented.
- Monitoring plan defined.

Evidence / artifacts:
- Curriculum plan and stage checklist.

## 37.01 Multi-Agent Coordination: Scope & Success Criteria

Scope (in): coordination protocols, shared context, conflict resolution.
Scope (out): large-scale swarm optimization.

Success metrics / KPIs:
- Coordination success >= 85% in multi-agent scenarios.
- Conflict resolution time <= 30 seconds.
- Shared context consistency >= 95%.

Acceptance criteria:
- Coordination protocol documented.
- Conflict resolution rules defined.
- Shared state schema defined.

Evidence / artifacts:
- Multi-agent coordination spec.

## 38.01 Task Planning & Goal Decomposition: Scope & Success Criteria

Scope (in): goal decomposition, task graphs, replanning logic.
Scope (out): full autonomous planning research.

Success metrics / KPIs:
- Plan success rate >= 80% on benchmark tasks.
- Average replans <= 2 per episode.
- Plan generation time <= 5 seconds.

Acceptance criteria:
- Task graph schema defined.
- Decomposition heuristics documented.
- Planning evaluation protocol documented.

Evidence / artifacts:
- Planning spec + evaluation plan.

## 39.01 Memory & Context Retrieval: Scope & Success Criteria

Scope (in): episodic memory storage, retrieval, context stitching.
Scope (out): long-term knowledge base integration.

Success metrics / KPIs:
- Retrieval precision >= 0.8, recall >= 0.7 on benchmark queries.
- Retrieval latency <= 100 ms (p95 <= 200 ms).
- Memory hit rate >= 70% on relevant queries.

Acceptance criteria:
- Memory schema and retention rules defined.
- Retrieval API documented.
- Context stitching policy documented.

Evidence / artifacts:
- Memory retrieval spec.

## 40.01 Deployment & Runtime Orchestration: Scope & Success Criteria

Scope (in): deployment strategy, runtime monitoring, rollback policy, health checks.
Scope (out): full multi-region production scaling.

Success metrics / KPIs:
- Service uptime >= 99.5% in staging.
- MTTR <= 30 minutes for controlled incidents.
- Deployment success rate >= 95%.

Acceptance criteria:
- Deployment and rollback playbooks documented.
- Health check endpoints and alerting rules defined.
- Runtime telemetry requirements documented.

Evidence / artifacts:
- Orchestration runbook and monitoring checklist.
