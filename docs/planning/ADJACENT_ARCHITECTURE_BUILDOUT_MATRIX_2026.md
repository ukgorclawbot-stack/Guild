# Adjacent Architecture Build-out Matrix (Build What We Have)

**Date**: March 7, 2026  
**Scope**: AAS + Library + Merlin (primary), with Guild/MyFortress/Workbench/AndroidApp integration lanes  
**Mode**: Planning-only (no execution started)

---

## Why this exists

This document translates the current ecosystem’s strongest existing architecture into **adjacent, high-significance build-outs**.

Core method:
1. Reuse proven primitives first (contracts, queueing, approvals, fallback taxonomy, runbooks)
2. Expand one adjacency at a time
3. Preserve fail-closed governance and recommendation-first promotion
4. Keep Library as authority, Merlin as producer, AAS as orchestrator

---

## Existing architecture anchors (already present)

- **Contract-first governance**: `contracts/schema/*`, `contracts/contracts.json`, Library validators
- **Discovery engine patterns**: Library `plugins/discovery_engine`, `scripts/aas_discovery.py`; Merlin `merlin_discovery_engine.py`
- **Fallback and drift controls**: Merlin routing taxonomy, drift reviews, fallback reason signals
- **Approval/event surfaces**: AAS approvals + event bus + WS flows
- **Runbook and gate culture**: runbooks/checklists/verify docs across repos

These anchors reduce net-new risk and support a “build out what we have” strategy.

---

## High-significance adjacent build-outs

## 1) Policy Frontier Engine

- **Significance**: Converts policy from static guardrails into a continuously evaluated frontier
- **Anchor reuse**: MyFortress policy patterns + Merlin evidence outputs + Library contracts
- **Primary placement**: `Library` (policy contract authority), `Merlin` (policy probes), `AAS` (enforcement orchestration)
- **Contract additions**:
  - `policy.frontier.proposal.v1`
  - `policy.frontier.decision.v1`
  - `policy.frontier.effect.v1`
- **Plugin/API surface**:
  - Library: `plugins/policy_frontier`
  - Merlin: discovery task type `policy_frontier_probe`
  - AAS: `/policy/frontier/*` read-only + approval routes
- **Benefit**: Faster policy adaptation with auditable evidence
- **Risk**: Policy churn; mitigation via approval gates + staged rollout

## 2) Experiment-to-Contract Promotion Pipeline

- **Significance**: Formal path from experiment evidence to contract version proposals
- **Anchor reuse**: Merlin experiment outputs + Library schema validation + Decisions log cadence
- **Primary placement**: `Library` + `Merlin`
- **Contract additions**:
  - `experiment.evidence.packet.v1`
  - `contract.promotion.proposal.v1`
  - `contract.promotion.verdict.v1`
- **Plugin/API surface**:
  - Library CLI: `discovery propose-contract`
  - Merlin discovery output mode: `promotion_candidate`
- **Benefit**: Less architecture drift and faster codification
- **Risk**: Premature standardization; mitigation via confidence thresholds

## 3) Capability Lifecycle Optimizer

- **Significance**: Systematic automation for idea→prototype→stable→deprecate transitions
- **Anchor reuse**: Existing lifecycle language from roadmaps + Library version registry scripts
- **Primary placement**: `Library` (registry/decision authority), `AAS` (cross-repo rollout)
- **Contract additions**:
  - `capability.lifecycle.state.v1`
  - `capability.lifecycle.transition.v1`
  - `capability.lifecycle.debt.v1`
- **Plugin/API surface**:
  - Library: `plugins/lifecycle_optimizer`
  - AAS: lifecycle event publisher + projection dashboard hooks
- **Benefit**: Lower lifecycle debt, cleaner deprecations
- **Risk**: Over-automation; mitigation via recommendation-only defaults

## 4) Drift Signal Federation

- **Significance**: Unified drift signals (config/contract/runtime/policy) with shared severity model
- **Anchor reuse**: `ops.drift.signal.v1` planning assets + Merlin drift checklists
- **Primary placement**: `Library` contract authority, `Merlin` and `AAS` producers/consumers
- **Contract additions**:
  - `ops.drift.signal.v2` (typed drift classes + remediation hints)
  - `ops.drift.bundle.v1`
- **Plugin/API surface**:
  - Library validator + indexer
  - AAS stream projection for drift heatmaps
- **Benefit**: Faster detection and cross-repo comparability
- **Risk**: Alert noise; mitigation via thresholding and dedupe windows

## 5) Work Packet Reliability Kernel

- **Significance**: Canonical state/event model for job/work packet progression
- **Anchor reuse**: Local agent host packet lifecycle + event envelopes + approval flows
- **Primary placement**: `AAS` core + local agent host plugin, with contract authority in `Library`
- **Contract additions**:
  - `work.packet.event.v2`
  - `work.packet.projection.v1`
  - `work.packet.replay.request.v1`
- **Plugin/API surface**:
  - AAS: `/jobs/*` cohesive surface (compat shims for legacy packet paths)
- **Benefit**: Better replayability, cleaner handoffs, lower orchestration split-brain
- **Risk**: Migration complexity; mitigation via compatibility adapters

## 6) Confidence-Weighted Routing Fabric

- **Significance**: Routing decisions based on confidence, cost, risk, and fallback posture
- **Anchor reuse**: Merlin fallback taxonomy + AAS capability routing + policy gates
- **Primary placement**: `Merlin` (scoring producer), `AAS` (routing executor), `Library` (schema)
- **Contract additions**:
  - `routing.decision.explained.v1`
  - `routing.confidence.profile.v1`
- **Plugin/API surface**:
  - Merlin scorer module
  - AAS route policy adapter with dry-run mode
- **Benefit**: Higher quality/cost balance and better explainability
- **Risk**: Score instability; mitigation via holdout eval windows

## 7) Portfolio Rebalance Automator

- **Significance**: Monthly rebalance recommendations across discovery tracks and roadmap lanes
- **Anchor reuse**: Omnidirectional loop + weekly/monthly cadence + KPI digest concepts
- **Primary placement**: `Library` + `Merlin`
- **Contract additions**:
  - `portfolio.rebalance.recommendation.v1`
  - `portfolio.rebalance.decision.v1`
- **Plugin/API surface**:
  - Library report generator
  - Merlin forecasting worker
- **Benefit**: Better resource allocation and less strategic drift
- **Risk**: Overfitting to recent signals; mitigation via trailing-window blend

## 8) Incident-to-Pattern Compiler

- **Significance**: Converts incidents into reusable runbook/policy/test patterns automatically
- **Anchor reuse**: Existing incident runbooks and fallback test evidence in Merlin/Guild
- **Primary placement**: `Guild` + `Merlin`, with contract indexing in `Library`
- **Contract additions**:
  - `incident.pattern.extract.v1`
  - `runbook.pattern.apply.v1`
- **Plugin/API surface**:
  - Guild: quality gate to require pattern extraction
  - Merlin: narrative + evidence synthesis
- **Benefit**: Institutional learning compounding
- **Risk**: Low-quality pattern extraction; mitigation via manual accept/reject gate

## 9) Offline-First Mission Queue

- **Significance**: Durable mobile/offline operations for command and approval continuity
- **Anchor reuse**: Android outbox worker + AAS WS/events + approval endpoints
- **Primary placement**: `AndroidApp` + `AAS`
- **Contract additions**:
  - `mission.queue.command.v1`
  - `mission.queue.sync.result.v1`
- **Plugin/API surface**:
  - AAS queue sync endpoints
  - Android mission thread model + sync diagnostics
- **Benefit**: Field resilience, fewer lost operations
- **Risk**: Conflict resolution complexity; mitigation via deterministic ordering + idempotency keys

## 10) Research Methodology Recommender

- **Significance**: Picks best research method per hypothesis type to improve signal quality
- **Anchor reuse**: Merlin methodology goals + evidence packet structure
- **Primary placement**: `Merlin` (engine), `Library` (schema + catalog)
- **Contract additions**:
  - `research.method.recommendation.v1`
  - `research.method.outcome.v1`
- **Plugin/API surface**:
  - Merlin planner extension: `recommend_methodology`
- **Benefit**: Higher experiment yield and shorter time-to-evidence
- **Risk**: Bias to historical methods; mitigation via exploration quota

---

## Priority execution lanes (planning sequence)

## Lane A (First): Contract + Governance Expansion (Library-led)

- Targets: #2, #3, #4
- Objective: Standardize evidence/promotions/lifecycle/drift semantics before deeper automation
- Output: New schema set + validators + examples + compatibility policy notes

## Lane B (Second): Producer Intelligence Expansion (Merlin-led)

- Targets: #1, #6, #10
- Objective: Increase quality of proposals/recommendations/signals entering governance
- Output: Extended discovery workers, scoring outputs, methodology recommendations

## Lane C (Third): Orchestration and Runtime Convergence (AAS-led)

- Targets: #5, #9
- Objective: Unify runtime job semantics and improve operational resilience (online/offline)
- Output: Cohesive job/event APIs, replay-friendly storage model, mobile sync consistency

## Lane D (Cross-cutting): Reliability Learning Flywheel (Guild/MyFortress/Workbench)

- Targets: #7, #8
- Objective: Convert operating history into compounding quality/security/productivity gains
- Output: rebalance cadence artifacts, incident pattern compilers, gate integrations

---

## 30-day planning deliverables (no execution)

1. Draft schema stubs + examples for Lane A contracts
2. Define acceptance rubric for promotion/rebalance decisions
3. Specify Merlin producer output profile for Lanes B/D
4. Specify AAS compatibility bridge for job/event convergence in Lane C
5. Publish a single cross-repo dependency matrix for all 10 build-outs

---

## Build-out readiness rubric

Use this before moving any build-out from planning to implementation:

- **Contract readiness**: schema + examples + validator path defined
- **Governance readiness**: approval owner + fail-closed gate defined
- **Operational readiness**: runbook + rollback path defined
- **Evidence readiness**: measurable success/failure criteria defined
- **Compatibility readiness**: migration/interop impact documented

If any category is missing, status remains **incubate**.

---

## Final recommendation

Adopt the sequence **A → B → C → D** with Library+Merlin hybrid governance:

- Library remains canonical source of truth (contracts, validation, promotion policy)
- Merlin remains high-throughput discovery and recommendation producer
- AAS remains orchestration/runtime integrator

This preserves existing strengths and minimizes re-architecture risk while unlocking adjacent, high-significance growth.
