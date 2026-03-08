# Lane D: Reliability Learning Flywheel Plan

**Date**: March 7, 2026  
**Status**: Planning only (no implementation started)  
**Lane Owner**: Guild + MyFortress + Workbench (cross-cutting), with Library indexing and Merlin synthesis  
**Targets**: #7 Portfolio Rebalance Automator, #8 Incident-to-Pattern Compiler

---

## Objective

Convert operating history into compounding quality, security, and productivity gains through recurring rebalance decisions and structured incident pattern extraction.

---

## Build-Outs in Scope

## D1) Portfolio Rebalance Automator (#7)

### Purpose
Generate monthly recommendations to rebalance discovery tracks, investment lanes, and capability lifecycle focus.

### Proposed Contracts

1. `portfolio.rebalance.recommendation.v1`
2. `portfolio.rebalance.decision.v1`

### Contract Stub Designs

#### `portfolio.rebalance.recommendation.v1`
- **Producer**: Merlin forecasting worker + Library analytics
- **Consumer**: Governance council, planning dashboards
- **Core fields**:
  - `recommendation_id`, `period_start`, `period_end`
  - `current_allocation`, `proposed_allocation`
  - `expected_gain`, `risk_assessment`, `confidence_score`
  - `evidence_refs[]`, `generated_at_utc`

#### `portfolio.rebalance.decision.v1`
- **Producer**: Governance council workflow
- **Consumer**: Workbench planning execution, Library decision index
- **Core fields**:
  - `decision_id`, `recommendation_id`, `decision`
  - `accepted_changes[]`, `rejected_changes[]`, `conditions[]`
  - `decision_owner`, `decided_at_utc`, `effective_period`

### Governance Gate
- **Owner**: Portfolio Governance Council
- **Fail-Closed Default**: no allocation changes without explicit decision
- **Escalation**: high-risk reallocation (>threshold shift) requires CTO confirmation

---

## D2) Incident-to-Pattern Compiler (#8)

### Purpose
Convert incidents into reusable runbook/policy/test patterns with acceptance gates to prevent repeat failures.

### Proposed Contracts

1. `incident.pattern.extract.v1`
2. `runbook.pattern.apply.v1`

### Contract Stub Designs

#### `incident.pattern.extract.v1`
- **Producer**: Guild incident pipeline + Merlin narrative synthesis
- **Consumer**: Library pattern index, Workbench quality gates
- **Core fields**:
  - `extract_id`, `incident_id`, `root_cause_class`, `failure_signature`
  - `recommended_pattern_type` (`runbook|policy|test|lint_rule`)
  - `pattern_payload_ref`, `confidence_score`, `extracted_at_utc`

#### `runbook.pattern.apply.v1`
- **Producer**: Workbench or Guild gate integration
- **Consumer**: Repo-specific CI/gates + Library audit
- **Core fields**:
  - `apply_id`, `extract_id`, `target_repo`, `target_path`
  - `apply_mode` (`proposed|applied|rejected`)
  - `validation_result`, `reviewer`, `applied_at_utc`

### Governance Gate
- **Owner**: Reliability Review Board
- **Fail-Closed Default**: pattern proposals require human accept/reject; no auto-apply by default
- **Escalation**: critical incident patterns can be fast-tracked with temporary mandatory gate

---

## Cross-Repo Dependency Matrix (Lane D)

| Contract | Producer | Consumer | Authority | Depends On |
|---|---|---|---|---|
| `portfolio.rebalance.recommendation.v1` | Merlin + Library | Governance council | Library | Lane A lifecycle/debt + Lane B outcomes |
| `portfolio.rebalance.decision.v1` | Governance workflow | Workbench, Library | Library | `portfolio.rebalance.recommendation.v1` |
| `incident.pattern.extract.v1` | Guild + Merlin | Library, Workbench | Library | Lane A drift + incident evidence |
| `runbook.pattern.apply.v1` | Workbench/Guild gates | CI/gates, Library | Library | `incident.pattern.extract.v1` |

---

## Acceptance Rubric (Lane D)

### Contract Readiness
- Recommendation/extract contracts include evidence references
- Pattern contracts include validation result fields
- Decision contracts include accepted vs rejected deltas

### Governance Readiness
- Council ownership and voting thresholds documented
- Reliability board approval path defined
- Emergency fast-track path documented for critical incidents

### Operational Readiness
- Monthly rebalance cadence fixed and published
- Incident extraction SLA defined
- Gate integration strategy defined per repo class

### Evidence Readiness
- Rebalance accuracy measured (expected vs realized gains)
- Pattern effectiveness measured (repeat incident reduction)
- Time-to-pattern publication tracked

### Compatibility Readiness
- Existing runbook processes remain supported
- Gate integration can run in proposed mode before enforced mode
- No hard dependency on all repos adopting simultaneously

---

## Monthly Cadence Model

### Week 1: Data Aggregation
- Collect lifecycle, debt, drift, and outcome metrics
- Build recommendation candidates

### Week 2: Recommendation Drafting
- Publish `portfolio.rebalance.recommendation.v1`
- Prepare incident pattern extracts for council review

### Week 3: Governance Decisions
- Vote on rebalance proposals
- Accept/reject incident-derived pattern candidates

### Week 4: Execution and Retrospective
- Apply approved rebalances and patterns
- Measure early impact and capture deltas

---

## 30-Day Planning Deliverables (Lane D)

1. Contract stubs + examples for 4 Lane D contracts
2. Monthly rebalance decision rubric and voting policy
3. Incident extraction taxonomy and quality thresholds
4. Pattern apply modes and CI integration design
5. KPI definitions for compounding reliability gains

---

## Implementation Order (When Approved to Start)

1. `incident.pattern.extract.v1` (capture first)
2. `runbook.pattern.apply.v1` in proposed mode
3. `portfolio.rebalance.recommendation.v1`
4. `portfolio.rebalance.decision.v1`
5. Turn on enforced pattern gates for critical classes

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Low-quality pattern extraction | Noise in governance process | Manual accept/reject gate + confidence thresholds |
| Rebalance overfitting | Poor allocation decisions | Trailing-window blend + holdout validation |
| Gate fatigue | Team friction | Proposed mode first, then targeted enforcement |
| Slow decision cadence | Lost learning loop value | Fixed monthly calendar + SLA ownership |

---

## Exit Criteria (Planning Complete)

- Rebalance and incident pattern contract families documented
- Governance ownership and monthly cadence approved
- Pattern proposed-mode and enforced-mode rollout design complete
- KPI framework defined for compounding improvement tracking

