# Phase 2B & Omnidirectional Roadmap Bridge
**Date**: March 28, 2026

---

## Where Phase 2B Fits in the Omni-Map

Phase 2B monitoring is a **Lane D** (Reliability Flywheel) implementation. It feeds the incident-to-pattern compiler and enables the portfolio rebalance automator.

### Omnidirectional Vector: **Reliability** (Lane D anchor)

From omni-map:
- **Vector**: Automation → Full-spectrum automation, reliability loop
- **Lane**: Lane D (Reliability Learning Flywheel) + Lane C (Runtime Convergence)
- **Authority**: AAS + Guild + Workbench

### What Phase 2B Delivers to Lane D

**Phase 2B Tier 1** (next 3-4 weeks):
- Custom metrics framework → Application teams can submit operational metrics
- HA coordinator → Monitors can survive coordinator failures (reliability)
- Multi-region → Can detect regional failures (global awareness for rebalance)

**Phase 2B Tier 2/3** (later):
- Advanced anomaly detection → Incident extraction signal (feeds incident-to-pattern)
- Automated remediation → Foundation for auto-healing actions
- Distributed tracing → Detailed incident context for pattern extraction

---

## Mapping to Lane D Contracts

### Contract: `incident.pattern.extract.v1`

Phase 2B enables this by:
1. **Custom metrics** - Apps submit domain-specific failure signals
2. **Anomaly detection** - Statistical + ML models identify patterns
3. **Incident runbooks** - Existing Phase 2A runbooks (5 scenarios)
4. **EventCorrelator** - Detects cascading failures (root cause)

Producer: **Guild monitoring stack** (Phase 2A/2B)  
Output: Event stream → Merlin narrative synthesis → Pattern extract

---

### Contract: `runbook.pattern.apply.v1`

Phase 2B enables this by:
1. **Alert routing** - Webhooks can trigger automated gates
2. **Remediation framework** - Tier 1 stubs coordinator API
3. **Operator guides** - Quick reference + incident runbooks
4. **Health checks** - Validate pattern application success

Producer: **Workbench/Guild gates** (triggered by monitoring)  
Input: Pattern recommendations → CI gates → Monitoring validates success

---

## How Phase 2B Feeds Lane D

```
Phase 2A/2B Monitoring Stack
├─ Webhook handler (alert ingestion)
├─ Metrics hub (provider topology + custom metrics)
├─ Event correlator (cascade/pattern detection)
└─ Incident runbooks (5 documented scenarios)
    ↓
Event stream to Merlin
├─ Incident extraction
├─ Root cause analysis
└─ Pattern generation
    ↓
Pattern contracts (incident.pattern.extract.v1)
├─ Recommended pattern type
├─ Failure signature
└─ Confidence score
    ↓
Lane D: Incident-to-Pattern Compiler
├─ Review by Reliability Board
├─ Generate runbook.pattern.apply.v1
└─ Apply patterns to repos
    ↓
Workbench gates validate
├─ Pattern effectiveness
├─ Feedback to monitoring
└─ Portfolio rebalance data
```

---

## Phase 2B Tier 1 Alignment with Omni-Map

### Timeline Alignment

**Phase 2B Tier 1**: 3-4 weeks (ending ~mid-April)
- Feeds incident data to Merlin (continuous)
- Runbooks validated in production (current)
- Custom metrics available for Workbench gates (new)

**Phase 2B Tier 2** (April-May): 4-6 weeks
- ML anomaly detection (Prophet, LSTM)
- Distributed tracing integration
- Pattern extraction pipeline

**Lane D Operations**: Starts April 1, 2026 (monthly cadence)
- Week 1: Data aggregation (from Phase 2B monitoring)
- Week 2: Pattern extraction (from Merlin)
- Week 3: Governance decisions
- Week 4: Apply patterns, measure impact

### Handoff Points

**From Phase 2A/2B to Merlin**:
- Incident events (structured)
- Alert metadata (severity, affected providers, timeline)
- Correlation signals (cascade relationships)
- Runbook references (which runbook was used)

**From Merlin to Lane D**:
- Pattern extracts (incident.pattern.extract.v1)
- Narrative analysis (why incidents happen)
- Confidence scores (how likely this pattern matters)
- Recommended gates (which tests/policies to add)

**From Lane D back to Phase 2B**:
- Applied runbooks (validate effectiveness)
- Pattern feedback (did the fix work?)
- Rebalance decisions (change monitoring config per portfolio shift)

---

## Governance & Contracts

### Authority Chain

Library (federation authority)  
└─ AAS (orchestration runtime)  
   └─ Guild (monitoring implementation)  
      └─ Phase 2B (incident data producer)

### Contract Compliance

Phase 2B produces data that must conform to:

1. **incident.pattern.extract.v1** shape
   - Event must include: timestamp, root_cause, failure_signature, confidence
   - Phase 2B provides: EventCorrelator analysis + runbook metadata

2. **Evidence requirements**
   - Must trace back to original alerts/metrics
   - Must include correlation reasoning
   - Phase 2B provides: Full webhook→metric→alert→correlation chain

3. **Validation gates**
   - Pattern confidence must be > threshold (Reliability Board sets)
   - Duplicate patterns must be deduplicated (by Merlin)
   - Applied patterns must be tracked (runbook.pattern.apply.v1)

---

## Implementation Notes for Phase 2B

### Custom Metrics for Tier 1

Why custom metrics matter for Lane D:
- Application teams submit business metrics (customer impact)
- Monitoring correlates with infrastructure metrics (SLO impact)
- Patterns can now include business context (portfolio decisions)

Example:
- Alert: "API latency > 1000ms for 5min"
- Custom metric: "customer_checkout_errors > 100/min"
- Pattern: "When latency spikes AND checkout errors rise, drain provider X"

### HA Coordinator for Tier 1

Why HA matters for Lane D:
- Coordinator failover creates a distinct incident pattern
- Monitoring captures failover success/failure
- Patterns prevent repeated coordinator outages

### Multi-Region for Tier 1

Why regions matter for Lane D:
- Regional failures are distinct incident classes
- Portfolio rebalance may differ by region
- Patterns can be region-specific (compliance, cost, latency)

---

## Deliverables for Lane D Authority

### Phase 2B Tier 1 (3-4 weeks)

For **Reliability Review Board** (Lane D owner):

1. **Incident feed specification**
   - Schema for events from Phase 2B
   - Mapping to incident.pattern.extract.v1
   - SLA for event delivery to Merlin

2. **Custom metrics guide**
   - How applications use /metrics/custom/submit
   - Business metric examples
   - Validation rules

3. **HA coordinator guide**
   - How failover impacts monitoring
   - Detection + alerting for coordinator issues
   - Recovery procedures

4. **Runbook effectiveness tracking**
   - Which Phase 2A runbooks apply per incident type
   - Metrics to track after runbook execution
   - Feedback to Lane D pattern compiler

### Phase 2B Tier 2/3 (Later)

For **Governance Council** + **Reliability Board**:

1. **Anomaly detection models**
   - Statistical models deployed (isolation forest, Z-score)
   - ML models ready for evaluation (Prophet, LSTM)
   - Tuning parameters for false positive rate

2. **Auto-remediation framework**
   - Coordinator action types available
   - Safeguards + rollback procedures
   - Approval workflow per action severity

3. **Pattern effectiveness metrics**
   - Repeat incident reduction % per pattern
   - Time-to-resolution improvement
   - False positive rate per model

---

## Federation & Submodule Integration

### Guild Role

- Monitoring implementation (Phase 2B Tier 1)
- Event producer for Merlin
- Incident runbook executor
- Pattern effectiveness validator

### Library Role

- Contract definitions (incident.pattern.extract.v1, etc.)
- Pattern index (searchable library of applied patterns)
- Evidence archive (decision lineage)
- Authority over incident classification

### Merlin Role

- Narrative synthesis (why incidents happen)
- Pattern generation (recommended runbooks/policies/tests)
- Confidence scoring
- Handoff to Lane D

### Workbench Role

- Gate integration (apply patterns)
- Portfolio decision execution
- Pattern feedback (did it work?)
- Rebalance scheduling

---

## Decision Checklist for Phase 2B Tier 1

Before kickoff, confirm:

- [ ] Phase 2B aligns with Lane D objectives (incident-to-pattern)
- [ ] Custom metrics don't conflict with existing
