# Self-AI Building AI (AutoML Program) (Draft)

This doc adapts the "AI that builds AI" brainstorm into an AAS-compatible,
safety-first, contract-driven program.

Important clarification:
- This is not "recursive self-improvement" of the hub brain.
- It is an orchestrated AutoML pipeline that can:
  - propose training runs
  - execute them within bounded budgets
  - evaluate and register artifacts
  - recommend promotion/rollback

## Why this exists

Use cases:
- create specialized models for narrow tasks
- adapt to new environments via controlled training
- automate experiment design and evaluation

## Non-goals (MVP)

- Unbounded architecture search.
- Online weight updates in production without human approval.
- Automatically deploying models without evaluation gates.

## Core components (AAS mapping)

### 1) Objective definition

The system must know what "good" means.

MVP rule:
- Objectives are explicit and versioned.

Planned artifacts:
- Eval suite definitions (tests + metrics)
- Promotion thresholds
- Safety constraints

### 2) Experiment planner

Inputs:
- requirements + constraints
- available base models
- compute budget

Outputs:
- an experiment plan (set of training jobs + eval jobs)

### 3) Training executor

Responsibilities:
- run fine-tunes / distillation / adapters
- log provenance (data, code, config)
- produce model artifacts

Scheduling:
- runs in background/batch lanes (never starve interactive inference)
- see `docs/planning/TASK_PROCESSING_LANES_AND_BATCHING.md`

### 4) Evaluation harness

Responsibilities:
- run standardized eval suites
- compare against baselines
- detect regressions (quality/safety)

### 5) Model registry and lineage

Responsibilities:
- store:
  - artifact ids
  - configs
  - eval results
  - model cards
  - lineage (parent model + training data)

### 6) Promotion controller

MVP posture:
- recommendation-only by default
- promotion requires explicit approval
- rollback is first-class

## Safety constraints

Bounded autonomy:
- hard caps on:
  - number of experiments per period
  - training time
  - GPU hours
  - dataset size

Governance requirements:
- all experiments must be auditable
- explicit owner for promotion decisions

## Roadmap (phased)

Phase 1: Fine-tune within constraints
- pick base model from allowlist
- run adapter/fine-tune jobs
- evaluate and recommend

Phase 2: Limited architecture modifications
- controlled hyperparameter search
- controlled adapter topology changes

Phase 3: Modular assembly
- compose prebuilt components ("LEGO" approach)
- prefer proven blocks over novel architectures

Phase 4: Full lifecycle automation (bounded)
- automated scheduling + evaluation + recommendation
- still gate promotions

Phase 5: Self-improvement (carefully scoped)
- improve the planner using feedback from outcomes
- do not expand capability without governance review

## Planned contracts (not yet drafted)

Control-plane requests/results:
- `ModelBuildRequest` / `ModelBuildResult`
- `TrainingJob` / `TrainingJobResult`
- `EvalRun` / `EvalRunResult`
- `ModelArtifact`
- `ModelCard`
- `ModelLineage`

## Success metrics

- model quality improvements on eval suites
- regression rate (should drop over time)
- time-to-specialized-model
- compute efficiency (quality gain per GPU-hour)

## Open questions

- Which tasks are eligible for training automation?
- How do we sandbox training code to prevent supply-chain risk?
- What is the minimum viable model registry (file-based vs service)?

## Personalized LLM track (MAX vs LITE)

We treat personalized LLM building as a sub-track:
- start with LITE (fast iteration)
- scale to MAX only if evaluation + governance justify it

See:
- `docs/planning/PERSONALIZED_LLM_MAX_LITE.md`
