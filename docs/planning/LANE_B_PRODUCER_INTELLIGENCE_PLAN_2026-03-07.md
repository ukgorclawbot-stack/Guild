# Lane B: Producer Intelligence Expansion Plan

**Date**: March 7, 2026  
**Status**: Planning only (no implementation started)  
**Lane Owner**: Merlin (producer) + Library (contract authority) + AAS (executor)  
**Targets**: #1 Policy Frontier Engine, #6 Confidence-Weighted Routing Fabric, #10 Research Methodology Recommender

---

## Objective

Increase the quality, explainability, and governance-readiness of producer outputs before they reach runtime enforcement.

Lane B converts Merlin from "high-throughput signal producer" into "high-confidence recommendation producer" with auditable decision evidence.

---

## Build-Outs in Scope

## B1) Policy Frontier Engine (#1)

### Purpose
Evaluate policy boundaries continuously, propose policy frontier adjustments, and produce evidence-backed recommendations.

### Proposed Contracts

1. `policy.frontier.proposal.v1`
2. `policy.frontier.decision.v1`
3. `policy.frontier.effect.v1`

### Contract Stub Designs

#### `policy.frontier.proposal.v1`
- **Producer**: Merlin policy probe workers
- **Consumer**: Library governance, AAS policy surfaces
- **Core fields**:
  - `proposal_id`, `policy_domain`, `current_boundary`, `proposed_boundary`
  - `risk_delta`, `benefit_delta`, `confidence_score`
  - `supporting_evidence_packets[]` (references `experiment.evidence.packet.v1`)
  - `created_at_utc`

#### `policy.frontier.decision.v1`
- **Producer**: Library approval gate
- **Consumer**: AAS policy orchestrator
- **Core fields**:
  - `decision_id`, `proposal_id`, `decision` (`approved|deferred|rejected`)
  - `conditions[]`, `rationale`, `decided_by`, `decided_at_utc`, `effective_date`

#### `policy.frontier.effect.v1`
- **Producer**: AAS post-deployment monitor
- **Consumer**: Library analytics, Merlin feedback loop
- **Core fields**:
  - `effect_id`, `decision_id`, `observed_impact`, `incident_delta`, `latency_delta`
  - `policy_regression_detected` (bool), `rollback_recommended` (bool), `measured_at_utc`

### Governance Gate
- **Owner**: Federation Lead + Security Council
- **Fail-Closed Default**: `deferred`
- **Escalation**: Any policy expansion with `risk_delta > threshold` requires CTO sign-off

---

## B2) Confidence-Weighted Routing Fabric (#6)

### Purpose
Route actions by balancing confidence, cost, risk, and fallback posture.

### Proposed Contracts

1. `routing.decision.explained.v1`
2. `routing.confidence.profile.v1`

### Contract Stub Designs

#### `routing.confidence.profile.v1`
- **Producer**: Merlin scorer
- **Consumer**: AAS route policy adapter
- **Core fields**:
  - `profile_id`, `capability_id`, `confidence_score`, `cost_score`, `risk_score`
  - `fallback_tier`, `holdout_bucket`, `measured_at_utc`

#### `routing.decision.explained.v1`
- **Producer**: AAS routing engine
- **Consumer**: Audit, dashboards, postmortems
- **Core fields**:
  - `decision_id`, `request_id`, `selected_route`, `candidate_routes[]`
  - `scoring_breakdown` (confidence/cost/risk weights)
  - `fallback_reason`, `policy_constraints_applied[]`, `decided_at_utc`

### Governance Gate
- **Owner**: Runtime Architecture Owner
- **Fail-Closed Default**: route to safest fallback profile
- **Escalation**: score instability across holdout windows triggers rollout pause

---

## B3) Research Methodology Recommender (#10)

### Purpose
Recommend best research method per hypothesis type to increase signal quality and reduce evidence latency.

### Proposed Contracts

1. `research.method.recommendation.v1`
2. `research.method.outcome.v1`

### Contract Stub Designs

#### `research.method.recommendation.v1`
- **Producer**: Merlin planner extension (`recommend_methodology`)
- **Consumer**: Merlin experiment planner, Library review
- **Core fields**:
  - `recommendation_id`, `hypothesis_type`, `recommended_method`
  - `expected_signal_quality`, `expected_duration_days`, `confidence`
  - `alternatives[]`, `recommended_at_utc`

#### `research.method.outcome.v1`
- **Producer**: Merlin experiment tracker
- **Consumer**: Recommender tuning pipeline
- **Core fields**:
  - `outcome_id`, `recommendation_id`, `method_used`
  - `signal_quality_observed`, `duration_days_observed`, `evidence_acceptance_result`
  - `retrospective_notes`, `measured_at_utc`

### Governance Gate
- **Owner**: Research Lead
- **Fail-Closed Default**: recommendation-only (no forced method)
- **Escalation**: chronic low signal quality (>N failed outcomes) triggers method catalog review

---

## Cross-Repo Dependency Matrix (Lane B)

| Contract | Producer | Consumer | Authority | Depends On |
|---|---|---|---|---|
| `policy.frontier.proposal.v1` | Merlin | Library, AAS | Library | `experiment.evidence.packet.v1` |
| `policy.frontier.decision.v1` | Library | AAS | Library | `policy.frontier.proposal.v1` |
| `policy.frontier.effect.v1` | AAS | Library, Merlin | Library | `policy.frontier.decision.v1` |
| `routing.confidence.profile.v1` | Merlin | AAS | Library | Lane A evidence + drift inputs |
| `routing.decision.explained.v1` | AAS | Library, dashboards | Library | `routing.confidence.profile.v1` |
| `research.method.recommendation.v1` | Merlin | Merlin, Library | Library | Lane A evidence model |
| `research.method.outcome.v1` | Merlin | Merlin, Library | Library | `research.method.recommendation.v1` |

---

## Acceptance Rubric (Lane B)

### Contract Readiness
- Schema defined and examples valid
- Explanation fields present (no opaque scoring)
- Versioning/migration strategy documented

### Governance Readiness
- Approval owner assigned per contract family
- Fail-closed default declared
- Rollout pause/rollback triggers documented

### Operational Readiness
- Dry-run mode for routing and policy frontier
- Holdout windows for score stability
- Post-decision effects tracked

### Evidence Readiness
- Confidence calibration tracked over time
- Prediction vs outcome drift measured
- Recommendation acceptance rate measurable

### Compatibility Readiness
- AAS fallback compatibility preserved
- Existing routing decisions still auditable
- No forced policy enforcement in first rollout phase

---

## 30-Day Planning Deliverables (Lane B)

1. Schema stubs + examples for 7 Lane B contracts
2. Scoring explainability rubric and calibration policy
3. Dry-run rollout plan for routing + policy frontier
4. Method recommendation quality metrics and retrospective cadence
5. Cross-lane dependency map to Lane A and Lane C

---

## Implementation Order (When Approved to Start)

1. `routing.confidence.profile.v1` (scoring producer)
2. `routing.decision.explained.v1` (explainability + audit)
3. `policy.frontier.proposal.v1` + decision flow
4. `policy.frontier.effect.v1` (feedback loop)
5. `research.method.recommendation.v1`
6. `research.method.outcome.v1`

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Score instability | Flaky route selection | Holdout windows + rollback to safe route |
| Policy churn | Operational uncertainty | Staged rollout + approval conditions |
| Method bias | Reduced experimentation quality | Exploration quota + retrospective tuning |
| Opaque decisions | Low trust | Mandatory explained-decision contract fields |

---

## Exit Criteria (Planning Complete)

- All Lane B contract families documented (stubs + examples)
- Governance owners and fail-closed behavior defined
- Dry-run and rollback strategy approved
- KPI pack defined for first 60 days post-start

