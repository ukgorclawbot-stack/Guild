# Lane A: Governance Decision Model & Approval Flows

**Date**: March 7, 2026  
**Status**: Planning phase documentation  
**Audience**: Implementation team, approval owners, federation leads

---

## Executive Summary

This document specifies the **decision flows, approval gates, and fail-closed semantics** for Lane A contracts. It serves as the operational handbook for approvers and automation engines during implementation.

---

## Part 1: Decision Flows (Swimlane Diagrams)

### Flow 1: Experiment Evidence → Promotion Proposal → Verdict

```
┌─────────────────────────────────────────────────────────────────────┐
│ EXPERIMENT EVIDENCE FLOW                                              │
└─────────────────────────────────────────────────────────────────────┘

Merlin runs experiment
   ↓
Produces: experiment.evidence.packet.v1
   ↓ (contains evidence_type, confidence_score, p_value, sample_size)
Library validates packet
   ├─ Valid? → Packet indexed, notification sent
   └─ Invalid? → Logged, producer notified (fail-closed: no promotion without valid evidence)
   ↓
Human or automation decides: "Promote this evidence?"
   ├─ YES → Create contract.promotion.proposal.v1
   └─ NO → Stop
   ↓
contract.promotion.proposal.v1 created
   ├─ Includes: evidence_packets[], proposed_change[], approval_owner
   ├─ Library validates proposal structure
   └─ AAS dashboard displays for review
   ↓
Federation Lead reviews (or policy automation)
   ├─ Evidence confidence ≥ 0.75? → Continue
   │  └─ NO → Reject (fail-closed: require strong evidence)
   ├─ Breaking change? → Requires CTO sign-off
   │  └─ YES → Route to CTO
   │  └─ NO → Proceed
   ├─ Compatibility documented? → Continue
   │  └─ NO → Defer with condition
   ↓
DECISION
   ├─ Approved → contract.promotion.verdict.v1 (decision: approved)
   │           → AAS orchestrates schema update
   │           → Compatibility layer staged
   │           → Registry updated (effective_date: T+7 days)
   │
   ├─ Approved with conditions → contract.promotion.verdict.v1 (decision: approved_with_conditions)
   │                          → Conditions listed (e.g., migration guide)
   │                          → Re-review after conditions met
   │
   └─ Rejected → contract.promotion.verdict.v1 (decision: rejected)
              → Feedback to proposer
              → No schema changes
              → (Fail-closed: no changes without approval)

```

---

### Flow 2: Capability Lifecycle State Transition

```
┌─────────────────────────────────────────────────────────────────────┐
│ CAPABILITY LIFECYCLE TRANSITION FLOW                                 │
└─────────────────────────────────────────────────────────────────────┘

Capability in STATE_N (e.g., "beta")
   ↓
Human or automation initiates transition request
   ├─ Input: capability_id, target_state (e.g., "stable")
   ├─ Input: readiness_evidence (checklist of criteria)
   └─ Validates current_state → target_state is valid transition
   ↓
capability.lifecycle.transition.v1 created
   ├─ Includes: readiness_evidence[]
   ├─ Library reviews structure
   └─ Capability steward notified
   ↓
READINESS CHECK (Fail-Closed: Reject unless ALL criteria met)
   ├─ Test coverage ≥ 90%?
   │  ├─ YES → Continue
   │  └─ NO → Reject, list missing tests
   │
   ├─ Documentation complete?
   │  ├─ YES → Continue
   │  └─ NO → Reject, request updates
   │
   ├─ Performance validated?
   │  ├─ YES → Continue
   │  └─ NO → Reject, request perf test results
   │
   ├─ Security review passed?
   │  ├─ YES → Continue
   │  └─ NO → Reject, address security findings
   │
   ├─ Adoption threshold met?
   │  ├─ YES → Continue
   │  └─ NO → Reject, request wider adoption first
   │
   └─ Incident-free window?
       ├─ YES → Continue
       └─ NO → Defer (auto-retry in N days)
   ↓
All criteria met?
   ├─ YES → Proceed to approval
   └─ NO → Reject (fail-closed)
   ↓
APPROVAL (Capability Steward)
   ├─ Final decision: Approve or Reject
   ├─ If Approve → capability.lifecycle.state.v1 updated
   │             → state_entered_at_utc = now()
   │             → Changelog logged
   │             → Stakeholders notified
   │
   └─ If Reject → Transition request archived
              → Feedback provided
              → No state change (fail-closed)
```

---

### Flow 3: Drift Signal Detection → Escalation → Remediation

```
┌─────────────────────────────────────────────────────────────────────┐
│ DRIFT SIGNAL DETECTION & ESCALATION FLOW                             │
└─────────────────────────────────────────────────────────────────────┘

Merlin or AAS detects drift (config, contract, runtime, policy)
   ↓
ops.drift.signal.v2 created
   ├─ Includes: drift_type, severity, remediation_hint, runbook_reference
   ├─ Library validates signal
   └─ Signal indexed + aggregated
   ↓
SEVERITY CHECK (Fail-Closed: Escalate if critical)
   ├─ Severity = "critical"?
   │  ├─ YES → Escalate (fail-closed)
   │  └─ NO → Continue
   │
   ├─ Severity = "high" AND federation_action_required = true?
   │  ├─ YES → Escalate
   │  └─ NO → Continue
   │
   └─ Severity = "medium" or "low"?
       ├─ YES → Dashboard notification only (unless recurrence > threshold)
       └─ NO → Continue to escalation
   ↓
ESCALATION (On-Call Incident Lead)
   ├─ Automated ticket created
   ├─ Signal displayed with:
   │  ├─ expected_state vs observed_state
   │  ├─ remediation_hint
   │  └─ runbook_reference
   │
   ├─ On-call reviews
   │  ├─ Verified (not spurious)? → Continue
   │  └─ Spurious? → Dismiss with reason
   │
   └─ If verified:
       ├─ Assess impact
       ├─ Execute runbook or request remediation
       ├─ Monitor for resolution
       └─ Close ticket when resolved
   ↓
REMEDIATION
   ├─ Apply fix from remediation_hint
   ├─ Verify: New ops.drift.signal.v2 with drift_type="resolved"
   └─ Update capability.lifecycle.debt.v1 (status: resolved)

```

---

## Part 2: Approval Rubrics

### Rubric 1: Promotion Proposal Review

**Gate Owner**: Federation Lead  
**Escalation**: CTO (for breaking changes)  
**Turnaround SLA**: 2 business days

| Criterion | Required | Preferred | Fail Action |
|---|---|---|---|
| Evidence packets valid | ✓ | Yes | Reject |
| Confidence score | ≥ 0.70 | ≥ 0.80 | Defer (request more evidence) |
| P-value | < 0.10 | < 0.05 | Defer |
| Sample size | ≥ 10 | ≥ 50 | Defer |
| Breaking change? | No | No | Escalate to CTO |
| Compatibility notes | Required | Detailed | Defer |
| Migration path | Required | Step-by-step | Defer |
| Validator ready | Required | Unit tested | Defer |

**Decision Matrix**:
- All required ✓, all preferred ✓ → **Approve**
- All required ✓, some preferred ✗ → **Approve with conditions** (request improvements)
- Any required ✗ → **Defer** (fail-closed)
- Breaking change + strong evidence → Escalate to CTO; CTO decides

---

### Rubric 2: Lifecycle State Transition

**Gate Owner**: Repo Steward (or Federation Lead for cross-repo transitions)  
**Escalation**: Federation Lead + Security Council (if security concern)  
**Turnaround SLA**: 3 business days

**Example: Beta → Stable**

| Criterion | Target | Fail Action |
|---|---|---|
| Test coverage | ≥ 90% | Reject |
| Documentation completeness | README, API docs, migration guide | Reject |
| Performance validation | SLO validation complete; results documented | Reject |
| Security review | Zero critical issues | Reject |
| Adoption breadth | ≥ 3 repos; ≥ 2 weeks active use | Reject |
| Incident-free window | ≥ 14 days | Defer (auto-retry after window) |
| Dependency readiness | All upstream deps in stable+ | Reject |
| Runbook | Remediation/rollback documented | Reject |

**Decision**:
- All criteria met → **Approve** → state transitions to "stable"
- Any criterion unmet → **Reject** → stays in "beta"
- Incident-free window failure → **Defer** → re-evaluate in 14 days

---

### Rubric 3: Drift Signal Escalation

**Gate Owner**: On-Call Incident Lead  
**Escalation**: Ops Manager + CTO (if multiple repos affected)  
**Turnaround SLA**: 30 minutes (critical), 2 hours (high)

| Criterion | Critical | High | Medium | Low |
|---|---|---|---|---|
| **Severity** | critical | high | medium | low |
| **Auto-Escalate?** | YES | Conditional | NO | NO |
| **Verification Required** | YES | YES | Recommended | No |
| **SLA for Response** | 30 min | 2 hours | 1 business day | 3 business days |
| **Runbook Required** | YES | YES | Recommended | No |
| **Multi-repo?** | Escalate to Ops | Conditional escalation | Notify repo leads | Dashboard only |

**Decision Matrix**:
- Severity=critical → **Auto-escalate** (fail-closed: assume critical unless proven otherwise)
- Severity=high + federation_action_required=true → **Escalate**
- Severity=high + single repo → **Dashboard notification**; on-call reviews next rotation
- Severity=medium/low → **Dashboard only**; escalate if recurrence > 3 in 24h

---

## Part 3: Ownership & RACI Matrix

### Promotions (Experiment → Contract)

| Role | Responsibility |
|---|---|
| **Merlin Producer** | Run experiments, emit `experiment.evidence.packet.v1` |
| **Library Authority** | Validate packets, maintain promotion schema, execute approval gate |
| **Federation Lead** | Review proposals, approve/defer/reject, sign off on breaking changes |
| **CTO** | Escalation path for high-risk breaking changes |
| **AAS Orchestrator** | Execute verdict (stage schema, emit registry update, manage rollout) |

**RACI**:
- Experiment packet creation: **R**esponsible = Merlin, **A**ccountable = Merlin, **C**onsulted = Library, **I**nformed = Federation Lead
- Proposal review: **R** = Federation Lead, **A** = Federation Lead, **C** = CTO, **I** = Merlin, AAS
- Verdict execution: **R** = AAS, **A** = AAS, **C** = Library, **I** = Federation Lead

---

### Lifecycle Transitions (Capability State Changes)

| Role | Responsibility |
|---|---|
| **Repo Steward** | Prepare readiness evidence, request transitions |
| **Library Authority** | Validate transitions, maintain state schemas |
| **Capability Steward** | Review readiness, approve transitions |
| **Security Council** | Review security-related debt, approve stable→mature transitions |
| **AAS Orchestrator** | Execute state changes, notify stakeholders |

**RACI**:
- Readiness check: **R** = Repo Steward, **A** = Repo Steward, **C** = Library, **I** = Capability Steward
- Transition approval: **R** = Capability Steward, **A** = Capability Steward, **C** = Security Council, **I** = Repo Steward
- State update: **R** = AAS, **A** = AAS, **C** = Library, **I** = Steward

---

### Drift Escalation (Signal Detection → Remediation)

| Role | Responsibility |
|---|---|
| **Detector (Merlin/AAS)** | Produce `ops.drift.signal.v2`, include remediation hints |
| **Library Authority** | Validate and aggregate signals, run severity checks |
| **On-Call Incident Lead** | Verify signal, assess impact, execute remediation |
| **Ops Manager** | Escalation path for multi-repo drift, resource coordination |
| **Repo Leads** | Execute repo-specific remediation, close ticket |

**RACI**:
- Signal production: **R** = Detector, **A** = Detector, **C** = Library, **I** = On-Call
- Severity check: **R** = Library, **A** = Library, **C** = On-Call, **I** = Detector
- Escalation: **R** = On-Call, **A** = On-Call, **C** = Ops Manager, **I** = Repo Leads
- Remediation: **R** = Repo Leads, **A** = Repo Leads, **C** = On-Call, **I** = Detector

---

## Part 4: Fail-Closed Policy

### Core Principle

**"Unless explicitly approved, no change occurs. Defaults are conservative."**

### Application

#### Promotion Gate
- **Default**: Defer (no schema changes unless approved)
- **Exception**: None (all changes require approval)
- **Escalation**: If evidence marginal (0.70 ≤ conf < 0.75), defer and request more evidence

#### Lifecycle Gate
- **Default**: Reject (no state transition unless all criteria met + approved)
- **Exception**: Incident-free window can auto-defer (retry next week)
- **Escalation**: If security concern flagged, escalate to Security Council

#### Drift Escalation
- **Default**: Escalate if severity=critical OR (severity=high AND federation_action_required=true)
- **Exception**: None (critical signals always escalate)
- **Escalation**: If high-severity and unverified, still escalate but mark as "needs verification"

### Logging & Audit Trail

All decisions logged to `Library/decisions/` with:
- Decision ID (unique)
- Gate type (promotion/lifecycle/drift)
- Decision (approve/defer/reject/escalate)
- Decision maker
- Justification
- Timestamp
- Appeals process (if rejected, what needs to change?)

---

## Part 5: Escalation Paths & Escalation Owners

### Escalation 1: Promotion Decision Blocked

**Trigger**: Federation Lead cannot decide on breaking change  
**Escalation**: CTO  
**Information Required**: Evidence quality, impact assessment, compatibility plan  
**Turnaround SLA**: 3 business days  
**Decision**: CTO approves breaking change (with conditions) OR defers

---

### Escalation 2: Lifecycle Transition Stalled

**Trigger**: Repo Steward cannot meet readiness criteria  
**Escalation**: Federation Lead  
**Information Required**: Specific blockers, risk if forced, alternative timeline  
**Turnaround SLA**: 2 business days  
**Decision**: Federation Lead may approve deviation OR extend timeline

---

### Escalation 3: Drift Signal Unresolvable

**Trigger**: On-Call cannot resolve signal; requires multi-repo coordination  
**Escalation**: Ops Manager  
**Information Required**: Impact, root cause, repos affected, resources needed  
**Turnaround SLA**: 1 business day  
**Decision**: Ops Manager coordinates multi-repo response OR escalates to CTO

---

## Part 6: Automation Hooks & Policy Engines

### Automation 1: Proposal Auto-Approval (Optional)

**Condition**: Evidence quality high + no breaking changes + automation enabled  
**Policy**:
```
if (confidence_score ≥ 0.90 
    AND p_value < 0.01 
    AND breaking_change == false 
    AND auto_approve_enabled == true):
    verdict = approved
    notify(federation_lead, "Auto-approved promotion")
else:
    route_to_federation_lead()
```

**Default**: Disabled (all decisions manual); can be enabled after 30 days of stable operation

---

### Automation 2: Lifecycle Defer & Retry

**Condition**: All criteria met except incident-free window  
**Policy**:
```
if (all_criteria_met == true 
    AND incident_free_window < 14d):
    decision = deferred
    auto_retry_at = now() + 14d
    notify(steward, f"Transition will be auto-retried on {auto_retry_at}")
```

**Default**: Enabled (no human action required for retry)

---

### Automation 3: Drift Alert Deduplication

**Condition**: Same drift signal detected multiple times  
**Policy**:
```
if (signal_type == previous_signal_type 
    AND affected_resource == previous_resource 
    AND detected_within_4h):
    recurrence_count += 1
    if (recurrence_count > 3):
        severity = escalate_by_one_level
    notify(on_call, f"Recurring drift: {recurrence_count} occurrences")
else:
    create_new_signal()
```

**Default**: Enabled (reduce alert noise)

---

## Part 7: Reporting & Metrics

### KPIs to Track

1. **Promotion Gate**
   - Proposals per month
   - Approval rate (%)
   - Average decision turnaround (days)
   - Auto-approvals (if enabled)
   - Promoted schema utilization (%)

2. **Lifecycle Gate**
   - Transitions per month (by target state)
   - Rejection rate (%) + reasons
   - Average time in each state (days)
   - Capability debt accumulation (open items)

3. **Drift Escalation**
   - Signals per day (by severity)
   - Escalation rate (%) 
   - MTTR (mean time to remediation)
   - False positive rate (spurious signals)
   - Multi-repo coordination events

### Monthly Review Cadence

- **Week 1**: Data aggregation (all three gates)
- **Week 2**: Trend analysis + anomaly detection
- **Week 3**: Bottleneck review (slow approvals, high rejection rates)
- **Week 4**: Process improvement recommendations

---

## Part 8: Implementation Checklist

Before enabling any gate:

- [ ] Decision owner trained on rubric
- [ ] Approval criteria encoded in validator/check
- [ ] Escalation path communicated to team
- [ ] Audit logging in place
- [ ] Dashboard displaying pending decisions
- [ ] SLA monitoring in place
- [ ] Mock drill run (test gate with synthetic decision)
- [ ] Runbook published for gate operators

---

## Next Steps for Implementation Team

1. **Gate Coding** — Encode rubrics into Library validators and AAS approval logic
2. **Dashboard Build** — Create AAS views for pending proposals/transitions/signals
3. **Automation Policy** — Code policy engines (auto-approval, defer/retry, deduplication)
4. **Team Training** — Walk through rubrics with decision owners
5. **Mock Drills** — Run end-to-end flows with synthetic data
6. **Go-Live** — Phased rollout (Lane A #2 promotion pipeline first)

