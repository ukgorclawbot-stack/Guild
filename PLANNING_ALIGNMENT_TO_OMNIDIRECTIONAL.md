# Planning Alignment to Omnidirectional Roadmap

**Document Type**: Master Alignment Doc | Single Source of Truth  
**Created**: 2026-03-28  
**Scope**: Phase 2B planning alignment to Lane D (Reliability Flywheel)  
**Authority**: Omnidirectional Roadmap, Lane D authority  
**Purpose**: Prevent drift across macro-sessions, maintain federation contracts, ensure Phase 2B satisfies omni-map commitments

---

## 1. Authority Hierarchy (Sacred - Don't Override)

```
┌─────────────────────────────────────────────────────────────┐
│ Omnidirectional Vectored Branching Roadmap (Master Authority)│
│ docs/planning/OMNIDIRECTIONAL_VECTORED_BRANCHING_..._2026.md│
└──────────────────────────────┬──────────────────────────────┘
                               │
                    ┌──────────┴──────────┐
                    │                     │
        ┌───────────▼─────────┐  ┌───────▼──────────────┐
        │ Lane D Authority     │  │ Other Lanes (A,B,C) │
        │ Reliability Flywheel │  │ (Out of scope)       │
        │ _PLAN_2026-03-07.md  │  └────────────────────┘
        └───────────┬─────────┘
                    │ (defines contracts)
        ┌───────────▼─────────────────────┐
        │ Phase 2B Architecture Decisions  │
        │ (this document + kickoff docs)   │
        └───────────┬─────────────────────┘
                    │ (implements contracts)
        ┌───────────▼──────────────┐
        │ Phase 2B Tier 1 Code      │
        │ (custom metrics, HA, etc) │
        └──────────────────────────┘
```

**Rule**: Lane D authority is read-only. Phase 2B must satisfy Lane D contracts, not redefine them.

---

## 2. Lane D Contract Definitions (From Authority)

### 2.1 Incident Producer Contract: `incident.pattern.extract.v1`

**Source**: `LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md`, Section "Incident Pattern Extraction"

**What Phase 2B Must Produce**:
- Structured incident events (JSON)
- Event format: `{incident_id, timestamp, severity, component, cause_category, affected_services, metrics_delta, remediation_status}`
- Delivery mechanism: Event stream to Merlin (TBD: Kafka, NATS, HTTP)
- SLA: Events produced within 2 minutes of anomaly detection
- Idempotency: Each incident_id is unique; retries don't create duplicates

**Phase 2B Implementation Status**:
- ✅ Custom anomaly detection (statistical models) → generates incidents
- ✅ Coordinator idempotency layer → prevents duplicate events
- ✅ Event correlator → maps metrics → incident_cause_category
- ⏳ Merlin handoff endpoint (Tier 1) → will be ready for integration
- ⏳ Event delivery SLA monitoring (Tier 2) → will be added

**Where in Code**: `core/events/alert_generator.py`, `core/events/event_correlator.py`, `core/events/idempotency.py` (Tier 1)

---

### 2.2 Remediation Pattern Contract: `runbook.pattern.apply.v1`

**Source**: `LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md`, Section "Pattern-Based Remediation"

**What Phase 2B Must Support**:
- Receive remediation patterns from Lane D (Merlin output)
- Pattern format: `{pattern_id, trigger_condition, actions[], execution_mode}`
- Execution modes: `advisory` (logs), `semi-auto` (requires approval), `auto` (executes)
- Response format: `{execution_id, pattern_id, actions_taken[], success, timestamp}`
- SLA: Respond to pattern within 30 seconds

**Phase 2B Implementation Status**:
- ✅ Framework stubs (coordinator API) → ready for Tier 1
- ⏳ Basic remediation actions (scale, restart, circuit-break) → Tier 2
- ⏳ Pattern approval workflow → Tier 2/3
- ⏳ Pattern execution audit log → Tier 3

**Where in Code**: `core/events/mesh_coordinator_integration.py`, `core/remediation/` (Tier 1-3)

**Note**: Auto-remediation deferred to Tier 2 to avoid risk in Tier 1 (manual review required).

---

## 3. Federation Contracts (From AGENTS.md)

### 3.1 Library Discovery Contract

**Authority**: `docs/AGENTS.md`, Guild Operating Principles

**What Guild Must Maintain**:
- Discovery artifacts in `library/contracts/discovery/*.schema.json`
- Backward compatibility with Library federation schema
- No breaking changes to contract structure

**Phase 2B Status**:
- ✅ No new contracts needed for Tier 1
- ⏳ If custom metrics need discovery, will add in Tier 2
- No Library changes required

---

### 3.2 CI Triage Integration

**Authority**: `docs/AGENTS.md`, Section "Validation Requirements"

**What Phase 2B Must Do**:
- Run local test suite before commit (91 + new tests)
- Verify federation contract validation
- Confirm CI triage integration still works
- Validate against Library discovery schema

**Phase 2B Status**:
- ✅ Local test suite defined (Phase 2B Tier 1: 161 tests target)
- ✅ Federation contract validation in CI pipeline
- ✅ No CI triage breaks planned
- Action: Add test runs to git workflows before Tier 1 kickoff

---

## 4. Phase 2B Alignment to Lane D

### 4.1 How Phase 2B Closes the Reliability Flywheel

```
Lane D: Incident Detection → Pattern Extraction → Pattern Application → Validation

Phase 2B Role:
  ✅ Incident Detection: Thresholds (Phase 2A) + Anomaly Detection (Phase 2B Tier 1)
  ✅ Pattern Extraction: Event correlator → incident data producer
  ⏳ Pattern Application: Remediation framework stubs (Tier 1) → actions (Tier 2)
  ⏳ Validation: Observability loop (Tier 2+)
```

**Phase 2A Role**: Collects metrics, validates SLAs, alerts on thresholds  
**Phase 2B Role**: Enhances detection, correlates incidents, provides remediation hooks  
**Lane D Role**: Synthesizes patterns from incidents, distributes patterns, validates closure

**Handoff Points** (Sacred - Don't Change Without Approval):
1. Phase 2B → Merlin: `incident.pattern.extract.v1` events
2. Merlin → Phase 2B: `runbook.pattern.apply.v1` patterns
3. Phase 2B → Observability: Execution logs for validation loop

---

### 4.2 Architectural Decisions vs. Lane D Requirements

| Decision | Rationale | Lane D Alignment |
|----------|-----------|-----------------|
| **Custom Metrics Framework** (Tier 1) | Enable fine-grained anomaly detection | Feeds incident detection (contract satisfied) |
| **HA Coordinator + NATS** (Tier 1) | Prevent duplicate events, ensure idempotency | Enables `incident.pattern.extract.v1` SLA (2-min events) |
| **Multi-Region Monitoring** (Tier 1) | Coordinate detection across 3 regions | Prepares for regional pattern synthesis (Lane D future) |
| **Statistical Anomaly Models** (Tier 1) | Fast, deterministic, no ML ops overhead | Produces incident events for pattern extraction |
| **Distributed Tracing** (Tier 2 defer) | Not required for incident detection SLA | Will enhance pattern extraction quality later |
| **Auto-Remediation Framework** (Tier 1, stub) | Manual approval required; no auto actions | Framework ready for patterns; execution deferred to Tier 2 |

**Conclusion**: All Phase 2B Tier 1 decisions support Lane D `incident.pattern.extract.v1` contract. Tier 2+ decisions will complete `runbook.pattern.apply.v1` contract.

---

## 5. Drift Prevention Rules (Apply to All Sessions)

### 5.1 Golden Rule: Contracts First

**Before changing Phase 2B scope, implementation, or architecture**:
1. Check Lane D authority (`LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md`)
2. Verify change satisfies or improves contract (`incident.pattern.extract.v1` or `runbook.pattern.apply.v1`)
3. If change conflicts with contract, escalate to Lane D authority (Reliability Board)
4. Document decision in next session's continuity notes

**Example Drift Risk**: "Let's use ML anomaly detection (Prophet) instead of statistical models"
- **Check**: Does Phase 2A have Prophet library? (No)
- **Check**: Does Lane D require Prophet? (No - "anomaly detection approach TBD")
- **Check**: Does statistical model satisfy contract? (Yes - produces incident events on time)
- **Decision**: Statistical model is good. Prophet is Tier 2 optimization, not Tier 1 requirement.

---

### 5.2 Handoff Points Are Sacred

**Don't change without approval**:
1. Phase 2B → Merlin incident format (`incident.pattern.extract.v1`)
2. Merlin → Phase 2B pattern format (`runbook.pattern.apply.v1`)
3. Event delivery mechanism (Kafka/NATS/HTTP - TBD, decide in Tier 1)
4. SLA targets (2 min incidents, 30 sec pattern response)

**If you discover a handoff needs changing**:
1. Document why (e.g., "Incident format missing `affected_regions` field")
2. File an issue or comment in Phase 2B planning
3. Escalate to Merlin team + Lane D authority
4. Don't unilaterally change handoff format

---

### 5.3 Authority Chain Must Be Respected

**Decision Hierarchy**:
1. **Lane D Authority** (non-negotiable): Reliability Flywheel contracts
2. **Guild Governance** (read AGENTS.md): Federation, CI/CD, discovery
3. **Phase 2B Architecture Decisions** (this document): Custom metrics, HA, multi-region
4. **Tier 1/2/3 Roadmap** (PHASE_2B_KICKOFF.md): Implementation details

**When in doubt**:
- Check authority hierarchy above
- Don't skip steps (e.g., don't decide "let's use DynamoDB" without checking Lane D first)
- Document your reasoning in continuity notes for next agent

---

### 5.4 Single Source of Truth Files (Maintain These)

| File | Purpose | Update Frequency | Authority |
|------|---------|-------------------|-----------|
| OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md | Master omni-map | Quarterly (external) | Read-only |
| LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md | Lane D contracts | Quarterly (external) | Read-only |
| PLANNING_ALIGNMENT_TO_OMNIDIRECTIONAL.md | This file - phase 2b alignment | Per macro-session | Phase 2B team |
| PHASE_2B_KICKOFF.md | Implementation roadmap | Per tier start | Phase 2B team |
| PHASE_2B_OMNIDIRECTIONAL_BRIDGE.md | Detailed contract mapping | Per tier start | Phase 2B team |
| docs/AGENTS.md | Guild governance | As-needed | Guild authority |

---

## 6. Decision Checklist (For Future Sessions)

### Before Starting Any Phase 2B Task

- [ ] Read this document (PLANNING_ALIGNMENT_TO_OMNIDIRECTIONAL.md) - 5 min
- [ ] Skim Lane D authority (`LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md`) - 10 min
- [ ] Check PHASE_2B_KICKOFF.md for current tier status - 5 min
- [ ] Check git history for recent Phase 2B commits - 2 min
- [ ] Review test status: target is 161 tests passing for Tier 1 - 1 min

### Before Modifying Architecture or Scope

- [ ] Does the change satisfy a Lane D contract? (incident.pattern.extract.v1 or runbook.pattern.apply.v1)
- [ ] Does it align with one of the 6 architectural decisions? (custom metrics, HA, multi-region, anomaly detection, tracing, remediation)
- [ ] Does it fit in Tier 1 (3-4 weeks), Tier 2 (4-6 weeks), or Tier 3 (TBD)?
- [ ] Will it break a handoff point? (Merlin integration, event format, SLAs)
- [ ] Is it documented in PHASE_2B_KICKOFF.md or needs a new section?

**If you answer "no" to any question above**: Document the issue, file an item, escalate to team.

### Before Committing Code

- [ ] All new tests added to `tests/test_*.py`
- [ ] Test count updated in this session's notes
- [ ] Code passes local test suite (target: 161 tests)
- [ ] No breaking changes to Phase 2A functionality
- [ ] Docstrings and comments updated
- [ ] Code review checklist (if applicable)

### Before Creating a Handoff

Include in continuity notes:
- [ ] Current test count and passing rate
- [ ] Which Tier 1 tracks are in-progress
- [ ] Any blockers or decisions needed from team
- [ ] Which files to check first in next session
- [ ] Status of Lane D alignment (any concerns?)

---

## 7. Macro-Session Continuity

### Session N Ending Checklist

1. **Run full test suite**: Confirm test count and passing rate
2. **Update this document**: Refresh Section 4.2 decision status if changed
3. **Create/update continuity notes**: Save in `SESSION_CONTINUITY_[DATE].md`
4. **Commit**: `git commit -m "docs(phase2b): Update planning alignment [reason]"`
5. **Document blockers**: File issues for team approval before next session

### Session N+1 Starting Checklist

1. **Read this document**: PLANNING_ALIGNMENT_TO_OMNIDIRECTIONAL.md
2. **Check Lane D authority**: Any external changes? (Quarterly)
3. **Check continuity notes**: What was the blocker? What did the previous agent discover?
4. **Update todo list**: What's in_progress? What's pending?
5. **Confirm test status**: Should still be 161+ for Tier 1, not regressed

### Example Continuity Handoff

**Session 1 Ending**:
```
SESSION_CONTINUITY_2026-03-28.md:
- Completed Phase 2A validation, created alignment docs
- Phase 2B architecture decided: 6 decisions locked in
- Next session: Complete PLANNING_ALIGNMENT_TO_OMNIDIRECTIONAL.md (truncated)
- Blocker: Need team approval before Tier 1 kickoff (awaiting Merlin handoff format confirmation)
- Test status: 91/91 passing (Phase 2A), 0 new (Phase 2B Tier 1 not started)
- Files to check: PHASE_2B_KICKOFF.md, LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md
```

**Session 2 Starting**:
1. Agent reads PLANNING_ALIGNMENT_TO_OMNIDIRECTIONAL.md
2. Agent checks SESSION_CONTINUITY_2026-03-28.md → sees blocker is Merlin handoff
3. Agent either (a) waits for team approval, or (b) continues Tier 1 in parallel
4. Agent picks up where Session 1 left off without re-discovering anything

---

## 8. Known Risks & Mitigation

| Risk | Impact | Mitigation |
|------|--------|-----------|
| Phase 2B scope creep | Slips Tier 1 timeline (3-4 weeks) | Decisions locked; authority hierarchy enforced |
| Merlin handoff delayed | Blocks integration; incident events can't be produced | Document format early; parallelize Phase 2B Tier 1 |
| Lane D authority changes | Requires Phase 2B rework | Quarterly check; federation contract review |
| Multi-region complexity | Adds infrastructure cost/ops burden | Tier 1 monitoring only; no failover automation yet |
| Test coverage regresses | Hidden bugs in production | Target 161 tests; CI must pass before merge |

---

## 9. Success Criteria

### Phase 2B Tier 1 Complete (End of Macro-Session 2)

- ✅ 161 tests passing (91 Phase 2A + 70 Phase 2B Tier 1)
- ✅ Custom metrics framework deployed and producing data
- ✅ HA coordinator failover tested and working
- ✅ Multi-region monitoring dashboard showing data
- ✅ Merlin handoff format confirmed and ready for integration
- ✅ Code merged, documented, production-ready
- ✅ This document updated with final status
- ✅ Continuity notes handed off to next session

### Phase 2B Fully Complete (End of Phase 2B, ~10-12 weeks)

- ✅ Tier 1 + Tier 2 complete (161 + 100+ tests)
- ✅ Anomaly detection (ML + statistical) producing incident events
- ✅ Merlin integration live (incident events flowing)
- ✅ Auto-remediation patterns executing (semi-auto mode)
- ✅ Distributed tracing end-to-end (Jaeger or Tempo)
- ✅ Custom metrics fully operational
- ✅ Lane D Reliability Flywheel closed and validated

---

## 10. Document History

| Date | Session | Status | Notes |
|------|---------|--------|-------|
| 2026-03-28 | Session 1 | Created | Master alignment doc, Tier 1 roadmap locked, awaiting Merlin handoff format |

---

**Next Review**: Before Phase 2B Tier 1 implementation starts (waiting on Merlin team + Lane D approval)

**Contact for Updates**: Phase 2B team + Lane D authority (Reliability Board)

**Questions?** Check Section 5.4 (Single Source of Truth Files) or escalate via git issues.
