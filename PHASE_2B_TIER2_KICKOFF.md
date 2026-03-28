# Phase 2B Tier 2 Kickoff - Advanced Reliability Patterns

**Date**: March 28, 2026  
**Status**: STARTING  
**Authority**: PLANNING_ALIGNMENT_TO_OMNIDIRECTIONAL.md + LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md  

---

## What Tier 1 Got Us

### Solid Foundation (102 tests passing)
- ✅ **Track 1**: Custom Metrics Framework (36 tests)
  - User-defined metrics submission via REST API
  - Schema validation, TTL management, cardinality limits
  - Prometheus exposition format
  
- ✅ **Track 2**: HA Coordinator Foundation (35 tests)
  - Event queue with TTL for offline resilience
  - Idempotency layer prevents duplicates
  - NATS failover support
  
- ✅ **Track 3**: Multi-Region Monitoring (31 tests)
  - 3-region coordination (US-West, EU-West, APAC-Southeast)
  - Cascade detection for cross-region incidents
  - Regional + global status endpoints
  - Prometheus federation configuration
  - Grafana multi-region dashboards

**Impact**: Incident detection infrastructure complete. Now add pattern extraction and remediation.

---

## Phase 2B Tier 2: What We're Adding

### Strategic Focus
**Tier 2 closes two critical Lane D contracts**:
1. `incident.pattern.extract.v1` → Enhanced incident data for Merlin (production-ready)
2. `runbook.pattern.apply.v1` → Remediation pattern execution framework (enable auto-remediation)

### Three New Tracks

#### Track 1: Advanced Anomaly Detection (2-3 weeks)
**Problem**: Threshold-based alerts miss subtle degradation patterns  
**Solution**: Statistical anomaly detection models

**Scope**:
- **Statistical Models** (isolation forest, Z-score, seasonal decomposition)
- **Baseline Learning** (7-day, 30-day rolling windows)
- **Anomaly Alert Types** (distinct from threshold alerts)
- **False Positive Tuning** (per-metric thresholds)
- **Integration**: Feed into `incident.pattern.extract.v1`

**Files**:
- `core/anomaly/detector.py` - Anomaly detection engine
- `core/anomaly/models.py` - Statistical models
- `core/metrics/hub.py` - Extend baseline tracking
- `tests/test_anomaly_detection.py` - ~25 tests

**Output**: Anomaly incidents join threshold incidents in pattern extraction

---

#### Track 2: Pattern Extraction Engine (2-3 weeks)
**Problem**: Individual incidents don't show root cause. Need correlation.  
**Solution**: Event correlator that synthesizes incident patterns

**Scope**:
- **Event Correlation** (group related incidents by service/region/time)
- **Root Cause Inference** (affected components, cascade paths)
- **Pattern Synthesis** (extract reusable patterns)
- **Merlin Handoff** (emit `incident.pattern.extract.v1` events)
- **SLA Target**: 2 minutes incident → pattern event

**Files**:
- `core/events/event_correlator.py` - Incident grouping + correlation
- `core/events/pattern_synthesizer.py` - Pattern extraction
- `core/events/pattern_producer.py` - Merlin event emitter
- `tests/test_pattern_extraction.py` - ~30 tests

**Integration**: Reads from multi-region monitor + custom metrics + anomaly detector

---

#### Track 3: Remediation Framework (2-3 weeks)
**Problem**: We detect problems but can't act on patterns from Merlin  
**Solution**: Pattern execution framework with approval workflow

**Scope**:
- **Pattern Receiver** (listen for `runbook.pattern.apply.v1` from Merlin)
- **Action Executor** (scale, restart, circuit-break - framework only)
- **Approval Workflow** (for safety: advisory → semi-auto → auto modes)
- **Execution Logging** (audit trail for observability loop)
- **Coordinator Integration** (send requests to mesh coordinator)

**Files**:
- `core/remediation/pattern_handler.py` - Receive and validate patterns
- `core/remediation/action_executor.py` - Execute remediation actions
- `core/remediation/approval_manager.py` - Approval workflow
- `core/events/mesh_coordinator_integration.py` - Coordinator calls
- `tests/test_remediation_framework.py` - ~20 tests

**Note**: Phase 2B Tier 2 is framework + advisory/semi-auto. Full auto remediation is Tier 3.

---

## Architecture: How It All Fits Together

```
┌─────────────────────────────────────────────────────────────┐
│                   PHASE 2B TIER 1 (DONE)                    │
│  Metrics Hub + Custom Metrics + HA Coordinator + Multi-Reg  │
│                    (102 tests passing)                      │
└─────────────────────────────────────────────────────────────┘
                            ↓
        ┌───────────────────┬─────────────────┬──────────────┐
        ↓                   ↓                 ↓              ↓
┌──────────────────┐┌──────────────┐┌──────────────┐┌────────────┐
│  Threshold       ││  Anomaly     ││  Custom      ││  Multi-Reg │
│  Alerts          ││  Detection   ││  Metrics     ││  Cascade   │
│  (Phase 2A)      ││  (Tier 2)    ││  (Tier 1)    ││  (Tier 1)  │
└──────────────────┘└──────────────┘└──────────────┘└────────────┘
        │                   │                 │              │
        │                   │                 │              │
        └───────────────────┴─────────────────┴──────────────┘
                            ↓
        ┌─────────────────────────────────────────────────────┐
        │         Event Correlator (Tier 2 Track 2)          │
        │    Groups incidents by service/region/time         │
        │      Infers root causes & cascade paths            │
        └─────────────────────────────────────────────────────┘
                            ↓
        ┌─────────────────────────────────────────────────────┐
        │        Pattern Synthesizer (Tier 2 Track 2)        │
        │      Extracts reusable remediation patterns        │
        │              (< 2 min SLA)                         │
        └─────────────────────────────────────────────────────┘
                            ↓
        ┌─────────────────────────────────────────────────────┐
        │   Emit incident.pattern.extract.v1 to Merlin       │
        │           (Lane D Contract Fulfilled)              │
        └─────────────────────────────────────────────────────┘
                            ↓
        ┌─────────────────────────────────────────────────────┐
        │  Merlin synthesizes remediation patterns from       │
        │  incidents → emits runbook.pattern.apply.v1        │
        └─────────────────────────────────────────────────────┘
                            ↓
        ┌─────────────────────────────────────────────────────┐
        │   Remediation Handler (Tier 2 Track 3)            │
        │  Receives patterns → Executes with approval        │
        │    (Advisory → Semi-Auto → Auto Modes)            │
        └─────────────────────────────────────────────────────┘
                            ↓
        ┌─────────────────────────────────────────────────────┐
        │      Send Actions to Mesh Coordinator              │
        │    (scale, restart, circuit-break, etc.)          │
        └─────────────────────────────────────────────────────┘
```

---

## Success Criteria for Tier 2

### Test Coverage
- **Target**: 75+ new tests (100+ for all of Tier 2)
- **Track 1** (Anomaly): 25 tests
- **Track 2** (Patterns): 30 tests
- **Track 3** (Remediation): 20 tests
- **Total Phase 2B**: 102 (Tier 1) + 100 (Tier 2) = 202 tests

### Functionality
- ✅ Anomaly detection producing incidents within 30 sec of anomaly
- ✅ Pattern extraction < 2 min from incident detection
- ✅ Patterns valid JSON matching `incident.pattern.extract.v1` schema
- ✅ Remediation framework receives Merlin patterns
- ✅ Approval workflow blocks/approves/auto actions per mode
- ✅ Coordinator integration stubs callable (no actual remediation in Tier 2)

### Integration
- ✅ `incident.pattern.extract.v1` events flowing to Merlin (can be tested by capturing events)
- ✅ Merlin can send `runbook.pattern.apply.v1` patterns to Phase 2B (test with mock patterns)
- ✅ All endpoints documented + examples provided
- ✅ No breaking changes to Tier 1 APIs

### Documentation
- ✅ Anomaly detection tuning guide
- ✅ Pattern extraction architecture doc
- ✅ Remediation workflow diagram + approval SLA
- ✅ Merlin integration contract verification

---

## Implementation Plan (3-4 weeks)

### Week 1: Anomaly Detection (Track 1)
**Goal**: Detect subtle degradation patterns  
**Deliverables**:
1. Statistical models (isolation forest, Z-score)
2. Baseline learning (7-day, 30-day windows)
3. False positive tuning framework
4. Integration with metrics hub
5. 25 tests

**Risks**:
- False positive rate (tune empirically during tests)
- Baseline learning requires stable data (assume 7-day stable baseline available)
- Seasonal metrics (add seasonal decomposition if needed)

---

### Week 2: Pattern Extraction (Track 2)
**Goal**: Correlate incidents and extract patterns  
**Deliverables**:
1. Event correlator (group incidents)
2. Root cause inference (affected components)
3. Pattern synthesizer (reusable patterns)
4. Merlin event producer (`incident.pattern.extract.v1`)
5. 30 tests

**Risks**:
- Correlation heuristics (start simple: same service + same region + within 5 min)
- Pattern quality (manually validate first patterns)
- Merlin contract compatibility (coordinate with Merlin team)

---

### Week 3: Remediation Framework (Track 3)
**Goal**: Enable pattern-based remediation  
**Deliverables**:
1. Pattern receiver (listen for `runbook.pattern.apply.v1`)
2. Action executor framework (scale, restart, circuit-break)
3. Approval workflow (advisory → semi-auto → auto)
4. Execution logging (audit trail)
5. 20 tests

**Risks**:
- Safety (require human approval for auto actions in Tier 2)
- Coordinator integration (stub out; full integration Tier 2+)
- Pattern validation (reject malformed patterns)

---

### Week 4: Integration & Docs (All Tracks)
**Goal**: Everything works end-to-end  
**Deliverables**:
1. Integration tests (end-to-end scenarios)
2. Tuning guides (anomaly false positive rate, correlation thresholds)
3. Remediation approval workflow docs
4. Merlin integration verification
5. Final tests (100+ cumulative)

**Risks**:
- End-to-end timing (make sure pattern extraction < 2 min)
- Contract compliance (verify Merlin can consume events)
- False positives (may need tuning adjustments)

---

## Decisions to Make Before Starting

### 1. Anomaly Detection: Which Models First?

**Option A** (Recommended): Statistical models first (Z-score, isolation forest)
- Fast to implement (~1 week)
- Deterministic (no ML ops overhead)
- Good enough for production
- Can add Prophet/LSTM in Tier 2 (now) or Tier 3 (later)

**Option B**: Skip to ML models (Prophet, LSTM)
- More sophisticated
- Requires Prophet library + training
- Overhead: versioning, model retraining
- Overkill for initial anomaly detection

**Decision**: **Option A** (statistical models) for Tier 2. ML models stay optional Tier 2.

---

### 2. Pattern Extraction: Correlation Heuristic?

**Option A** (Simple): Same service + same region + within 5 minutes = related incidents
- Easy to implement
- Works for most scenarios
- Low false negatives

**Option B** (Complex): ML-based clustering (need to train on historical incidents)
- More accurate
- Requires incident history
- Overkill for Tier 2

**Decision**: **Option A** (simple heuristics). ML clustering is future optimization.

---

### 3. Remediation: Auto-Remediation in Tier 2?

**Option A** (Recommended): Framework + approval workflow (Tier 2), no auto actions
- Safe for production
- Framework ready for Merlin patterns
- Auto remediation deferred to Tier 3

**Option B**: Full auto remediation (restart services, scale, etc.)
- Risky in production
- Requires safety guards
- Better for Tier 3 after testing

**Decision**: **Option A** (framework + approval). Auto actions in Tier 3.

---

### 4. Event Transport: NATS vs. Kafka vs. HTTP?

**Current State**: Phase 2A uses NATS for mesh coordinator  
**Options**:
- **NATS**: Already integrated (use for Merlin handoff)
- **Kafka**: More robust (overkill for now)
- **HTTP**: Simple (polling overhead)

**Decision**: **NATS** (existing integration). Merlin can subscribe to topic.

---

## Known Constraints & Assumptions

1. **Merlin Integration**: Assumes Merlin team can subscribe to NATS topic for patterns
2. **Baseline Data**: Anomaly detection needs 7 days of stable metrics (assume available)
3. **Coordinator API**: Mesh coordinator API exists (Phase 2A assumption)
4. **Custom Metrics**: Custom metrics stable by Tier 2 (from Tier 1)
5. **Multi-Region Data**: Multi-region Prometheus federation working (from Tier 1)

---

## Files to Create/Modify

### New Files (Tier 2)
```
core/anomaly/
  ├─ detector.py (anomaly detection engine)
  ├─ models.py (Z-score, isolation forest, seasonal decomposition)
  └─ __init__.py

core/events/
  ├─ event_correlator.py (incident grouping)
  ├─ pattern_synthesizer.py (pattern extraction)
  └─ pattern_producer.py (Merlin event emitter)

core/remediation/
  ├─ pattern_handler.py (receive patterns)
  ├─ action_executor.py (execute actions)
  ├─ approval_manager.py (approval workflow)
  └─ __init__.py

tests/
  ├─ test_anomaly_detection.py (25 tests)
  ├─ test_pattern_extraction.py (30 tests)
  └─ test_remediation_framework.py (20 tests)

monitoring/
  ├─ anomaly-alerts.yml (Prometheus alert rules)
  └─ remediation-workflow.md (documentation)
```

### Modified Files (Tier 2)
```
core/metrics/hub.py
  ├─ Add baseline tracking (7-day, 30-day windows)
  └─ Add anomaly detection hook

core/events/mesh_coordinator_integration.py
  ├─ Add pattern producer initialization
  └─ Add remediation handler binding

core/web_server.py
  ├─ Add /anomaly endpoints (status, tuning)
  ├─ Add /patterns endpoints (list, status)
  └─ Add /remediation endpoints (execute, approval)
```

---

## Handoff Contracts (Sacred - Read Only)

### incident.pattern.extract.v1 (Phase 2B → Merlin)
```json
{
  "pattern_id": "uuid",
  "incident_ids": ["incident_001", "incident_002"],
  "service": "api-server",
  "region": "us-west",
  "root_cause": "database connection pool exhaustion",
  "affected_components": ["api", "cache"],
  "cascade_path": ["api → cache → db"],
  "severity": "critical",
  "timestamp": "2026-03-28T10:00:00Z",
  "detection_latency_ms": 1500
}
```

### runbook.pattern.apply.v1 (Merlin → Phase 2B)
```json
{
  "pattern_id": "uuid",
  "execution_id": "uuid",
  "trigger_pattern": "database_exhaustion",
  "actions": [
    {
      "action_type": "scale",
      "target_service": "api-server",
      "scale_to": 5
    }
  ],
  "execution_mode": "semi-auto",
  "approval_required": true,
  "sla_seconds": 30,
  "timestamp": "2026-03-28T10:00:00Z"
}
```

---

## Timeline

- **Week 1** (Mar 29 - Apr 4): Anomaly Detection (Track 1)
- **Week 2** (Apr 5 - Apr 11): Pattern Extraction (Track 2)
- **Week 3** (Apr 12 - Apr 18): Remediation Framework (Track 3)
- **Week 4** (Apr 19 - Apr 25): Integration, Testing, Docs

**Completion Target**: Late April 2026

---

## Next Steps (Right Now)

1. ✅ Read this document (done)
2. Create feature branches:
   - `feature/anomaly-detection`
   - `feature/pattern-extraction`
   - `feature/remediation-framework`
3. Start Week 1: Anomaly Detection
   - Create `core/anomaly/detector.py` + models
   - Implement Z-score, isolation forest
   - Add baseline tracking to metrics hub
   - Write 25 tests
4. Create session summary upon completion

---

## Authority & Approval

**Document Authority**: Phase 2B Architecture Decisions  
**Supersedes**: PHASE_2B_KICKOFF.md (Tier 2 section)  
**Lane D Authority**: LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md (incidents + patterns contracts)  
**Guild Authority**: PLANNING_ALIGNMENT_TO_OMNIDIRECTIONAL.md (no federation changes needed)  

**Approved for Implementation**: ✅ Ready to start

---

*Phase 2B Tier 2 begins now. Execute with confidence.*
