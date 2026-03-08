# Phase 5 Operator Quick Reference

## One-Line Summary

Multi-repo collective intelligence policy orchestration: **Routing (Phase 1) → Budget (Phase 2) → Gates (Phase 3) → Telemetry (Phase 4) → Validation (Phase 5)**

All 5 phases implemented, tested (29/29 ✅), committed.

## Quick Start Commands

### 1. Verify All Phases Installed

```bash
cd "c:\Dev library\AaroneousAutomationSuite"
python -m pytest tests/test_budget_enforcement.py \
                 tests/test_quality_gates_phase3.py \
                 tests/test_orchestrator_telemetry_phase4.py \
                 tests/test_phase5_go_no_go.py -q
```

Expected: `29 passed`

### 2. View KPI Dashboard (Phase 4)

```bash
python scripts/aas_show_kpis.py
```

Displays:
- Routing Efficacy %
- Guild Claim Rate (tasks/hour)
- Autopilot Success %
- Budget Utilization %
- Gate Failures (by gate)

### 3. Run Phase 5 Validator (Go/No-Go Decision)

```bash
python scripts/aas_phase5_go_no_go.py \
  --baseline-claim-rate 10 \
  --min-tasks 50
```

Returns:
- **Exit 0:** ✅ GO (merge to main)
- **Exit 2:** ⏸ PAUSE (investigate failures)
- **Exit 1:** ❌ ERROR (check telemetry)

### 4. Save Evidence Bundle

```bash
# Capture validator output
python scripts/aas_phase5_go_no_go.py \
  --baseline-claim-rate 10 \
  --min-tasks 50 \
  --json-out phase5_verdict_$(Get-Date -Format yyyyMMddHHmmss).json

# Archive telemetry
Copy-Item ".opencode/runs/telemetry/orchestrator_events.jsonl" \
          "phase5_telemetry_$(Get-Date -Format yyyyMMddHHmmss).jsonl"

# Archive KPI dashboard
python scripts/aas_show_kpis.py > phase5_kpi_dashboard_$(Get-Date -Format yyyyMMddHHmmss).txt
```

## Architecture Overview

```
┌─────────────────────────────────────────────┐
│ guild_idle_scheduler (entry point)          │
└────────────┬────────────────────────────────┘
             │
             ├─ Phase 1-2: PolicyOrchestrator.decide()
             │            ├─ Route to model
             │            ├─ Enforce budget
             │            └─ return: gates, cost
             │
             ├─ Phase 3: Convert gates → CLI commands
             │           Pass via OPENCODE_AUTOPILOT_MANDATORY_GATES
             │
             ├─ Phase 4: Emit telemetry
             │           ├─ routing_decision
             │           ├─ budget_allocation
             │           └─ (autopilot emits gate_result)
             │
             └─ Phase 5: Run aas_phase5_go_no_go.py
                         ├─ Read telemetry events
                         ├─ Compute KPIs
                         └─ Evaluate 6 thresholds
                            → GO or PAUSE
```

## Threshold Defaults (Adjustable)

| Check | Default | Meaning |
|-------|---------|---------|
| `--min-tasks` | 50 | Minimum tasks required for confidence |
| `--baseline-claim-rate` | **REQUIRED** | Tasks/hour baseline (user provides) |
| `--routing-efficacy` | 0.70 | 70% economy-first → dispatcher |
| `--autopilot-success` | 0.90 | 90% tasks with all gates pass |
| `--budget-utilization` | 0.95 | 95% of budget spent (< is good) |
| `--gate-concentration` | 0.30 | Single gate <30% of failures |

## Failure Diagnostics

### PAUSE: Insufficient Tasks
```
Check: min_tasks_threshold failed
Reason: observed_tasks (28) < min_tasks (50)
Action: Continue collecting data, aim for 50-100 tasks
```

### PAUSE: Routing Efficacy Low
```
Check: routing_efficacy failed
Reason: efficacy (0.45) < target (0.70)
Action: Review policy routing rules, check Merlin contract
```

### PAUSE: Gate Concentration
```
Check: gate_failure_concentration failed
Reason: pytest gate at 75% of failures (threshold: 30%)
Action: Fix pytest gate issues, redistribute failures
```

### PAUSE: Budget Overrun
```
Check: budget_utilization failed
Reason: utilization (1.15) > threshold (0.95)
Action: Review budget allocation strategy, increase tenants or reduce cost
```

## Telemetry Sink

**Location:** `.opencode/runs/telemetry/orchestrator_events.jsonl`

**Size Check:**
```powershell
(Get-Item ".opencode/runs/telemetry/orchestrator_events.jsonl").Length / 1MB
```

Expected:
- 50 tasks ≈ 15-20 KB
- 100 tasks ≈ 30-40 KB
- Healthy growth = collecting data

**Sample Event:**
```json
{
  "event_type": "gate_result",
  "payload": {
    "task_id": "abc-123-def",
    "gate_name": "pytest",
    "passed": true,
    "duration_ms": 1234
  },
  "ts_utc": "2026-03-07T14:23:45.123Z"
}
```

## Merging to Main (Post-GO)

```bash
# After receiving GO verdict (exit code 0):
cd "c:\Dev library\AaroneousAutomationSuite"
git checkout main
git merge --squash aas/phase5-collective-intelligence
git commit -m "feat: collective intelligence phases 1-5 (go/no-go approved)"
git tag v1.0.0-collective-intelligence
git push origin main --tags

# Archive evidence
mkdir -p .evidence/phase5_$(Get-Date -Format yyyyMMdd)
Copy-Item "phase5_verdict_*.json" ".evidence/phase5_$(Get-Date -Format yyyyMMdd)/"
Copy-Item "phase5_telemetry_*.jsonl" ".evidence/phase5_$(Get-Date -Format yyyyMMdd)/"
```

## Emergency Pause/Abort

If issues arise during sample collection:

```bash
# Abort Phase 5 validation (keep telemetry)
rm .opencode/runs/telemetry/orchestrator_events.jsonl

# Revert all phases
git reset --hard HEAD~1  # Reset last commit
git clean -fd           # Remove untracked files

# Start over
git checkout -b phase5-restart
```

## Contacts & Escalation

- **Phase 1-2 Issues:** Check PolicyOrchestrator, BudgetEnforcer, TenantManager
- **Phase 3 Issues:** Check QualityGateRegistry, Library schema, autopilot
- **Phase 4 Issues:** Check OrchestratorTelemetry sink, JSONL format
- **Phase 5 Issues:** Check aas_show_kpis.py, aas_phase5_go_no_go.py, thresholds

## Files to Monitor

| File | Purpose | Size Growth |
|------|---------|-------------|
| `.opencode/runs/telemetry/orchestrator_events.jsonl` | Event stream | 1 KB/task ~0.5 KB/gate |
| `tests/test_phase5_go_no_go.py` | Validator tests | Reference only |
| `scripts/aas_phase5_go_no_go.py` | CLI validator | Reference only |
| `scripts/aas_show_kpis.py` | KPI aggregator | Reference only |
| `.git/rebase-merge/` | Library submodule rebase | Monitor until complete |

## Checklist: Pre-Merge to Main

- [ ] All 29 tests passing (`pytest` run green)
- [ ] Telemetry sink growing (50-100 tasks collected)
- [ ] KPI dashboard runs without errors
- [ ] Phase 5 validator returns GO (exit code 0)
- [ ] Evidence bundle archived (verdict JSON + telemetry JSONL)
- [ ] Library submodule rebase complete
- [ ] Baseline claim rate documented
- [ ] Peer review completed
- [ ] Ready for tag & merge to main

---

**Status:** ✅ All phases ready for production validation
**Next:** Collect representative sample (50-100 tasks, 4-8 hours)
**Then:** Run Phase 5 validator for GO/PAUSE decision
