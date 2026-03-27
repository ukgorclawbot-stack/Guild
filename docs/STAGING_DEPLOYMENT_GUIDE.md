# Staging Deployment Guide

**Date:** March 7, 2026  
**System:** AAS Policy Orchestration Framework  
**Target:** Staging Environment Validation (Lane A)

---

## Objective

Validate the core 5-phase Policy Orchestration Framework (Lane A) in a staging environment before production deployment.

---

## Prerequisites

✅ All 105 tests passing (verified)  
✅ Documentation complete (7 MD files)  
✅ Data contracts versioned (12+ schemas)  
✅ Deployment checklist reviewed

---

## Staging Environment Setup

### 1. Environment Configuration

Create staging configuration file:

```bash
# staging.env
AAS_ENVIRONMENT=staging
AAS_LOG_LEVEL=DEBUG
AAS_TELEMETRY_ENABLED=true
AAS_TELEMETRY_OUTPUT_PATH=./telemetry/staging
AAS_BUDGET_ENFORCEMENT=true
AAS_QUALITY_GATES_ENABLED=true
AAS_PHASE5_VALIDATION=true
```

### 2. Deploy Lane A Components

```bash
# Navigate to AAS root
cd "c:\Dev library\AaroneousAutomationSuite"

# Activate virtual environment
.\.venv\Scripts\activate.ps1

# Run deployment script for Lane A
python scripts/deploy_lane_a_staging.py --env staging
```

### 3. Verify Component Health

```bash
# Check PolicyOrchestrator singleton
python -c "from aas.policy_orchestration import PolicyOrchestrator; print(PolicyOrchestrator())"

# Check BudgetEnforcer
python -c "from aas.budget_enforcer import BudgetEnforcer; print(BudgetEnforcer())"

# Check QualityGateRegistry
python -c "from aas.quality_gates import QualityGateRegistry; print(QualityGateRegistry())"

# Check TelemetryAggregator
python -c "from aas.telemetry import TelemetryAggregator; print(TelemetryAggregator())"
```

---

## Data Collection Phase

### Objective
Collect 50-100 representative task samples over 4-8 hours to validate policy decisions.

### Steps

1. **Start Staging Workload**

```bash
# Run staging orchestration
python scripts/aas_orchestrate_autonomy.py --env staging --duration 8h
```

2. **Monitor Telemetry Collection**

```bash
# Watch telemetry output
Get-Content ./telemetry/staging/routing_decisions.jsonl -Tail 10 -Wait
```

3. **Verify Sample Count**

```bash
# Count collected samples
python -c "import json; samples = [json.loads(line) for line in open('./telemetry/staging/routing_decisions.jsonl')]; print(f'Collected {len(samples)} samples')"
```

### Expected Metrics During Collection

- **Routing Decisions:** 50-100 recorded
- **Budget Allocations:** 50-100 recorded
- **Gate Validations:** 50-100 recorded
- **Telemetry Entries:** 200-400 recorded
- **Go/No-Go Decisions:** 50-100 recorded

---

## Phase 5 Validation

### Run Go/No-Go Validator

After collecting 50+ samples:

```bash
# Run Phase 5 validator
python scripts/aas_phase5_go_no_go.py \
  --baseline-claim-rate 10 \
  --min-tasks 50 \
  --telemetry-path ./telemetry/staging/routing_decisions.jsonl
```

### Expected Output

```json
{
  "verdict": "GO",
  "checks": {
    "sufficient_tasks": true,
    "routing_meets_threshold": true,
    "claim_rate_acceptable": true,
    "success_rate_meets_threshold": true,
    "budget_within_limits": true,
    "no_concentrated_gate_failures": true
  },
  "reasons": [
    "All validation checks passed",
    "Collected 87 tasks (≥50 required)",
    "Routing success: 94.3% (≥85% required)",
    "Claim rate: 8.2% (≤15.0% limit)",
    "Success rate: 95.4% (≥90% required)",
    "Budget usage: 74.8% (70-80% target)"
  ],
  "stats": {
    "observed_tasks": 87,
    "routing_success_rate": 94.3,
    "claim_rate": 8.2,
    "success_rate": 95.4,
    "budget_usage": 74.8
  }
}
```

### Verdict Interpretation

| Verdict | Meaning | Action |
|---------|---------|--------|
| **GO** | All checks passed | Proceed to production deployment |
| **PAUSE** | One or more checks failed | Investigate failures, adjust thresholds, repeat validation |

---

## Validation Checklist

Before proceeding to production:

- [ ] Collected ≥50 representative task samples
- [ ] Phase 5 validator returns **GO** verdict
- [ ] Routing success rate ≥85%
- [ ] Claim rate ≤15% (1.5x baseline)
- [ ] Success rate ≥90%
- [ ] Budget usage 70-80% (optimal range)
- [ ] No single gate failure >30% of total failures
- [ ] All components healthy (singleton instances responding)
- [ ] Telemetry output files present and valid JSON
- [ ] No error logs during collection period

---

## Troubleshooting

### Issue: Insufficient Task Samples

**Symptom:** Validator returns PAUSE with "insufficient tasks"

**Solution:**
```bash
# Extend collection period
python scripts/aas_orchestrate_autonomy.py --env staging --duration 12h
```

### Issue: Low Routing Success Rate

**Symptom:** Validator returns PAUSE with "routing below threshold"

**Solution:**
1. Review routing decision logs for patterns
2. Check for consistent gate failures
3. Adjust gate thresholds if appropriate
4. Investigate work packet characteristics

```bash
# Analyze routing failures
python scripts/analyze_routing_failures.py --telemetry ./telemetry/staging/routing_decisions.jsonl
```

### Issue: High Claim Rate

**Symptom:** Validator returns PAUSE with "claim rate too high"

**Solution:**
1. Review budget enforcement logs
2. Check for budget over-allocation
3. Adjust budget limits per run
4. Verify baseline claim rate is accurate

### Issue: Concentrated Gate Failures

**Symptom:** Validator returns PAUSE with "single gate >30% failures"

**Solution:**
1. Identify failing gate from stats
2. Review gate configuration
3. Check if gate is too strict
4. Investigate work packet quality issues for that gate type

```bash
# Show gate failure breakdown
python scripts/aas_show_kpis.py --telemetry ./telemetry/staging/routing_decisions.jsonl --show-gates
```

---

## Next Steps After GO Verdict

1. **Tag Staging Release**
   ```bash
   git tag -a v1.0.0-staging-validated -m "Lane A staging validation passed"
   git push origin v1.0.0-staging-validated
   ```

2. **Prepare Production Deployment**
   - Review [DEPLOYMENT_READY_CHECKLIST.md](DEPLOYMENT_READY_CHECKLIST.md)
   - Schedule production deployment window
   - Notify stakeholders of GO verdict

3. **Deploy Lane A to Production**
   - Follow Phase 1 deployment plan (48-72 hours)
   - Tag release: `v1.0.0-lane-a`
   - Monitor production metrics continuously

4. **Begin Lane B Staging**
   - After Lane A production stabilizes (48-72h)
   - Follow same validation process for Lane B

---

## Rollback Plan

If issues arise during staging validation:

1. **Stop Collection**
   ```bash
   # Terminate orchestration
   Stop-Process -Name "aas_orchestrate_autonomy" -Force
   ```

2. **Archive Telemetry**
   ```bash
   # Move telemetry for analysis
   Move-Item ./telemetry/staging ./telemetry/archive/staging-$(Get-Date -Format 'yyyyMMdd-HHmmss')
   ```

3. **Reset Environment**
   ```bash
   # Clean staging environment
   python scripts/clean_staging_environment.py
   ```

4. **Analyze Failures**
   - Review telemetry archive
   - Identify root causes
   - Update tests or configuration
   - Re-run full test suite
   - Repeat staging validation

---

## Success Criteria Summary

✅ **≥50 task samples** collected  
✅ **GO verdict** from Phase 5 validator  
✅ **Routing success ≥85%**  
✅ **Claim rate ≤15%**  
✅ **Success rate ≥90%**  
✅ **Budget usage 70-80%**  
✅ **No concentrated gate failures (≤30% per gate)**  
✅ **All components healthy**  

---

**Ready for Production:** Once all criteria met, proceed with [DEPLOYMENT_READY_CHECKLIST.md](DEPLOYMENT_READY_CHECKLIST.md) Phase 1.
