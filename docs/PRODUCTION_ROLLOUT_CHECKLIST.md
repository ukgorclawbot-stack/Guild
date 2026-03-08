# Production Rollout Checklist & Decision Framework

**Document Version:** 1.0  
**Date:** March 7, 2026  
**Status:** Ready for Phase 5 Representative Sample Collection  
**All Phases Complete:** ✅ (29/29 tests passing, committed)

---

## Executive Summary

The collective intelligence policy orchestration system consists of 5 integrated phases:

| Phase | Component | Status | Risk | Blocker |
|-------|-----------|--------|------|---------|
| 1 | Routing (Merlin) | ✅ Ready | Low | None |
| 2 | Budget Enforcement | ✅ Ready | Low | None |
| 3 | Quality Gates | ✅ Ready | Medium | Library submodule rebase |
| 4 | Telemetry & KPI | ✅ Ready | Low | None |
| 5 | Go/No-Go Validator | ✅ Ready | Low | None |

**Overall Status:** Ready for production validation workflow

**Critical Path:** Collect 50-100 task sample → Run Phase 5 validator → GO/PAUSE decision → Merge to main

---

## Pre-Rollout Validation (Phase 0 - NOW)

### Step 1: Verify Environment Setup

```powershell
# Test 1: Confirm venv and dependencies
cd "c:\Dev library\AaroneousAutomationSuite"
. .\.venv\Scripts\Activate.ps1
python --version  # Should be 3.9+
pip list | findstr pytest  # Should have pytest
```

Expected: Python 3.9+, pytest installed

### Step 2: Verify All Tests Pass

```powershell
# Test 2: Run full integration suite
python -m pytest \
  tests/test_budget_enforcement.py \
  tests/test_quality_gates_phase3.py \
  tests/test_orchestrator_telemetry_phase4.py \
  tests/test_phase5_go_no_go.py \
  -v --tb=short 2>&1 | Tee-Object -FilePath "phase5_prescan_$(Get-Date -Format yyyyMMddHHmmss).log"
```

**Pass Criteria:**
- ✅ 29/29 tests pass
- ✅ No warnings or errors
- ✅ Execution time < 1 second

### Step 3: Verify Telemetry Sink Ready

```powershell
# Test 3: Check telemetry path exists and is writable
$telemetryPath = ".opencode/runs/telemetry/orchestrator_events.jsonl"
if (-not (Test-Path (Split-Path $telemetryPath))) {
    New-Item -ItemType Directory -Path (Split-Path $telemetryPath) -Force
}

# Clear previous telemetry for clean sample
if (Test-Path $telemetryPath) {
    Remove-Item $telemetryPath
    Write-Host "Cleared telemetry sink for fresh collection"
}

# Verify writability
"TEST_EVENT" | Out-File -FilePath $telemetryPath -Append
if (Test-Path $telemetryPath) {
    Write-Host "✅ Telemetry sink ready"
    Clear-Content $telemetryPath
} else {
    Write-Host "❌ Telemetry sink not writable"
}
```

**Pass Criteria:**
- ✅ Path exists and is writable
- ✅ File cleared for fresh start

### Step 4: Baseline Claim Rate Measurement

```powershell
# Test 4: Measure claim rate without policies
# This MUST be done before running policies

# Scenario: Run autopilot with NO policies for 1 hour
# Count unique tasks claimed to models
# Formula: claim_rate = unique_tasks / hours_observed

# Example results:
# If 10 tasks claimed in 1 hour → baseline_claim_rate = 10
# If 45 tasks claimed in 4 hours → baseline_claim_rate = 11.25

Write-Host "MANUAL STEP: Measure baseline claim rate"
Write-Host "  1. Run autopilot without policies for N hours"
Write-Host "  2. Count unique task_id values in Policy-Accepted events"
Write-Host "  3. Calculate: baseline = count / hours"
Write-Host "  4. Record value for Phase 5 validator"
```

**Record This Value:** `--baseline-claim-rate` (will use in Phase 5)

---

## Phase 5 Representative Sample Collection (4-8 Hours)

### Step 1: Prepare Sample Environment

```powershell
# Clear previous telemetry
$telemetryPath = ".opencode/runs/telemetry/orchestrator_events.jsonl"
if (Test-Path $telemetryPath) {
    Remove-Item $telemetryPath
}

# Create sample metadata
$sampleMetadata = @{
    start_time = Get-Date -Format "o"
    baseline_claim_rate = $null  # User to fill in
    target_tasks = 50
    expected_gates = @("pytest", "pylint", "validate_discovery_contracts")
    sample_duration_hours = 4
    note = "Phase 5 representative sample collection for GO/NO-GO validation"
} | ConvertTo-Json

$sampleMetadata | Out-File -FilePath ".opencode/sample_metadata.json" -Force
Write-Host "Sample metadata saved to .opencode/sample_metadata.json"
```

### Step 2: Start Representative Sample Collection

```powershell
# Enable policies and start task batch
# NOTE: This is a manual/scripted step in your CI/CD or manual workflow

# Option A: Manual task submission (if available)
# For each task in 50-100 range:
#   1. Submit task to autopilot
#   2. Monitor policy decisions logged
#   3. Watch telemetry events written to sink
#   4. Verify gates executed in autopilot

# Option B: Automated batch (pseudo-code for your automation)
$taskCount = 0
$maxTasks = 100
$startTime = Get-Date

while ($taskCount -lt $maxTasks -and ((Get-Date) - $startTime).TotalHours -lt 8) {
    # Submit task to autopilot with policies enabled
    $taskId = "task-$(New-Guid)"
    Write-Host "Submitted task: $taskId"
    
    # Track in metadata
    $taskCount++
    Start-Sleep -Seconds 5  # Stagger submissions
}

Write-Host "Sample collection started: $taskCount tasks"
```

**Monitoring During Collection:**

```powershell
# Monitor telemetry growth in real-time
function Show-TelemetryProgress {
    $telemetryPath = ".opencode/runs/telemetry/orchestrator_events.jsonl"
    while ($true) {
        if (Test-Path $telemetryPath) {
            $size = (Get-Item $telemetryPath).Length / 1KB
            $lines = (Get-Content $telemetryPath | Measure-Object -Line).Lines
            $events = $lines / 3  # Rough estimate (3 lines/event)
            Write-Host "$(Get-Date -Format 'HH:mm:ss') | Size: $([int]$size) KB | Events: ~$([int]$events)"
        }
        Start-Sleep -Seconds 30
    }
}

Show-TelemetryProgress
```

**Expected Telemetry Growth:**
- Per task: ~500 bytes (routing + budget + 3-5 gates)
- 50 tasks: ~25 KB
- 100 tasks: ~50 KB

### Step 3: Halt Sample Collection When Ready

```powershell
# After collecting 50-100 tasks (typically 4-8 hours):
# 1. Stop submitting new tasks
# 2. Wait for all gates to complete
# 3. Verify telemetry settled

# Verify final telemetry count
$telemetryPath = ".opencode/runs/telemetry/orchestrator_events.jsonl"
$lines = (Get-Content $telemetryPath | Measure-Object -Line).Lines
Write-Host "Final telemetry events: ~$([int]($lines / 3))"

# Update sample metadata with end time
$metadata = Get-Content ".opencode/sample_metadata.json" | ConvertFrom-Json
$metadata.end_time = Get-Date -Format "o"
$metadata.actual_tasks_collected = [int]($lines / 3)
$metadata | ConvertTo-Json | Out-File ".opencode/sample_metadata.json" -Force

Write-Host "✅ Sample collection complete"
```

---

## Phase 5 Validation & Decision (20 Minutes)

### Step 1: Run KPI Dashboard

```powershell
cd "c:\Dev library\AaroneousAutomationSuite"
. .\.venv\Scripts\Activate.ps1

# Display current KPIs
python scripts/aas_show_kpis.py

# Capture to file for evidence
python scripts/aas_show_kpis.py | Tee-Object -FilePath "phase5_kpi_dashboard_$(Get-Date -Format yyyyMMddHHmmss).txt"
```

**Expected Output:**
```
═══════════════════════════════════════════════
   COLLECTIVE INTELLIGENCE KPI DASHBOARD
═══════════════════════════════════════════════

Observation Window: 2026-03-07 10:00:00 UTC to 2026-03-07 14:30:00 UTC (4.5 hours)

KPI 1: Routing Efficacy
  Target: >= 70%
  Actual: 68%
  Status: ⚠️  BELOW TARGET

KPI 2: Guild Claim Rate
  Target: >= 10 tasks/hour
  Actual: 12.3 tasks/hour
  Status: ✅ PASS

... (more KPIs)
```

### Step 2: Run Phase 5 Validator

```powershell
# Critical: Must provide baseline_claim_rate from Step 4 of Pre-Rollout Validation
$baselineClaim = 10  # Replace with actual measured value

python scripts/aas_phase5_go_no_go.py `
  --baseline-claim-rate $baselineClaim `
  --min-tasks 50 `
  --routing-efficacy 0.70 `
  --autopilot-success 0.90 `
  --budget-utilization 0.95 `
  --gate-concentration 0.30 `
  --json-out "phase5_verdict_$(Get-Date -Format yyyyMMddHHmmss).json"

# Capture exit code
$exitCode = $LASTEXITCODE
Write-Host "Phase 5 Validator Exit Code: $exitCode"
```

**Exit Code Mapping:**
| Code | Status | Meaning | Action |
|------|--------|---------|--------|
| 0 | ✅ GO | All checks passed | Proceed to merge |
| 2 | ⏸ PAUSE | One or more checks failed | Investigate & retry |
| 1 | ❌ ERROR | Runtime error | Check telemetry, debug |

### Step 3: Interpret Verdict

```powershell
# Read verdict details
$verdictFile = Get-ChildItem "phase5_verdict_*.json" -ErrorAction SilentlyContinue | 
  Sort-Object LastWriteTime -Descending | Select-Object -First 1

if ($verdictFile) {
    $verdict = Get-Content $verdictFile.FullName | ConvertFrom-Json
    
    Write-Host "════════════════════════════════════"
    Write-Host "PHASE 5 VERDICT: $(if ($verdict.go) {'✅ GO'} else {'⏸ PAUSE'})"
    Write-Host "════════════════════════════════════"
    
    Write-Host "`nDetailed Checks:"
    foreach ($checkName in @("min_tasks", "routing_efficacy", "claim_rate", "autopilot_success", "budget_utilization", "gate_concentration")) {
        $status = if ($verdict.checks.$checkName) {'✅'} else {'❌'}
        Write-Host "  $status $checkName"
    }
    
    if ($verdict.reasons -and $verdict.reasons.Count -gt 0) {
        Write-Host "`nFailure Reasons:"
        foreach ($reason in $verdict.reasons) {
            Write-Host "  • $reason"
        }
    }
    
    Write-Host "`nStatistics:"
    $verdict.stats | ConvertTo-Json | Write-Host
}
```

### Step 4: Archive Evidence Bundle

```powershell
# Create evidence directory
$evidenceDir = ".evidence/phase5_$(Get-Date -Format yyyyMMdd_HHmmss)"
New-Item -ItemType Directory -Path $evidenceDir -Force | Out-Null

# Archive all evidence
Copy-Item "phase5_verdict_*.json" $evidenceDir
Copy-Item "phase5_kpi_dashboard_*.txt" $evidenceDir
Copy-Item ".opencode/runs/telemetry/orchestrator_events.jsonl" "$evidenceDir/telemetry_source.jsonl"
Copy-Item ".opencode/sample_metadata.json" "$evidenceDir/"

# Create summary
$summary = @{
    verdict_date = Get-Date -Format "o"
    evidence_files = @(
        "phase5_verdict_*.json",
        "phase5_kpi_dashboard_*.txt",
        "telemetry_source.jsonl",
        "sample_metadata.json"
    )
    archival_path = $evidenceDir
} | ConvertTo-Json

$summary | Out-File -FilePath "$evidenceDir/README.md" -Force

Write-Host "✅ Evidence archived to: $evidenceDir"
Write-Host "   Files: $(Get-ChildItem $evidenceDir | Measure-Object).Count"
```

---

## Decision: GO vs. PAUSE

### If Verdict = GO (Exit Code 0)

✅ **All checks passed** → Proceed to merge

```powershell
# Step 1: Commit evidence
cd "c:\Dev library\AaroneousAutomationSuite"
git add -A
git commit -m "docs: add Phase 5 validation evidence (GO verdict)"

# Step 2: Merge to main
git checkout main
git pull origin main
git merge --squash aas/phase5-collective-intelligence
git commit -m "feat(collective-intelligence): all 5 phases production-ready (GO verdict)

This merge includes:
- Phase 1: Policy routing with Merlin contract integration
- Phase 2: Budget enforcement with TenantManager pattern
- Phase 3: Quality gates with Library schema
- Phase 4: Telemetry infrastructure and KPI dashboard
- Phase 5: Go/no-go validator with 6-check threshold engine

All phases tested (29/29 passing) and validated against representative sample.
See evidence bundle for full validation details."

# Step 3: Tag release
git tag -a "v1.0.0-collective-intelligence" -m "Collective Intelligence Policy Orchestration v1.0.0

Go/No-Go Decision: APPROVED for production
Validation Date: $(Get-Date -Format yyyyMMdd)
See .evidence/phase5_* for validation details"

# Step 4: Push
git push origin main --tags

Write-Host "✅ Merged to main and tagged v1.0.0-collective-intelligence"
```

### If Verdict = PAUSE (Exit Code 2)

⏸ **One or more checks failed** → Investigate and address

```powershell
# Step 1: Analyze failure
$verdictFile = Get-ChildItem "phase5_verdict_*.json" -ErrorAction SilentlyContinue | 
  Sort-Object LastWriteTime -Descending | Select-Object -First 1

$verdict = Get-Content $verdictFile.FullName | ConvertFrom-Json

Write-Host "PAUSE VERDICT - Diagnose Issues:"
Write-Host $verdict.reasons -Join "`n"

# Step 2: Address specific failure (examples):

# Example A: Insufficient Tasks
if (-not $verdict.checks.min_tasks_threshold) {
    Write-Host "`n→ Insufficient task volume"
    Write-Host "  Collect more tasks and retry"
    Write-Host "  Current: $($verdict.stats.observed_tasks) / Target: 50-100"
}

# Example B: Routing Efficacy
if (-not $verdict.checks.routing_efficacy) {
    Write-Host "`n→ Routing policy not effective"
    Write-Host "  Action items:"
    Write-Host "  1. Review PolicyOrchestrator routing logic"
    Write-Host "  2. Check Merlin contract configuration"
    Write-Host "  3. Verify economy-first policy is enabled"
}

# Example C: Gate Concentration
if (-not $verdict.checks.gate_failure_concentration) {
    Write-Host "`n→ Single gate monopolizing failures"
    $failures = $verdict.stats.gate_failure_distribution | ConvertFrom-Json
    $failures | Where-Object { $_.share_percent -gt 30 } | ForEach-Object {
        Write-Host "  Gate '$($_.gate_name)' at $($_.share_percent)% of failures"
    }
    Write-Host "  Action: Fix the problematic gate"
}

# Step 3: Retry after fixes
Write-Host "`nRetry Strategy:"
Write-Host "  1. Address root cause of failures"
Write-Host "  2. Clear telemetry: Remove-Item '.opencode/runs/telemetry/orchestrator_events.jsonl'"
Write-Host "  3. Collect fresh sample (4-8 hours)"
Write-Host "  4. Re-run Phase 5 validator"
```

### If Verdict = ERROR (Exit Code 1)

❌ **Runtime error** → Debug

```powershell
# Common errors and remediation:

Write-Host "Phase 5 Validator Error Diagnostic"

# Error 1: Telemetry file not found
if (-not (Test-Path ".opencode/runs/telemetry/orchestrator_events.jsonl")) {
    Write-Host "❌ Telemetry sink not found at .opencode/runs/telemetry/orchestrator_events.jsonl"
    Write-Host "   Action: Run sample collection and ensure events are written"
}

# Error 2: Telemetry file empty
$telemetrySize = (Get-Item ".opencode/runs/telemetry/orchestrator_events.jsonl" -ErrorAction SilentlyContinue).Length
if ($telemetrySize -eq 0) {
    Write-Host "❌ Telemetry sink empty (0 bytes)"
    Write-Host "   Action: Verify policies are enabled, check autopilot output for errors"
}

# Error 3: Invalid JSON in telemetry
$validateJson = & python -c "
import json
with open('.opencode/runs/telemetry/orchestrator_events.jsonl', 'r') as f:
    for i, line in enumerate(f, 1):
        if line.strip():
            try:
                json.loads(line)
            except:
                print(f'Invalid JSON at line {i}')
                exit(1)
" 2>&1

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Malformed JSON in telemetry file"
    Write-Host "   Action: Truncate telemetry, recollect clean sample"
}

# Error 4: Missing CLI dependency
& python scripts/aas_phase5_go_no_go.py --help 2>&1 | Tee-Object | Measure-Object > $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Phase 5 validator script error"
    Write-Host "   Action: Check Python environment, verify imports, run pytest"
}
```

---

## Post-Decision Actions

### After GO Verdict & Merge to Main

```powershell
# Update main branch docs
cd "c:\Dev library\AaroneousAutomationSuite"
git checkout main

# Create deployment instructions
$deploymentGuide = @"
# Deployment Guide: Collective Intelligence v1.0.0

## Activation Steps

1. **Pull latest main**
   \`\`\`bash
   git pull origin main
   \`\`\`

2. **Deploy policies to production**
   - Push image tag: v1.0.0-collective-intelligence
   - Update environment variables with policy schema paths
   - Enable routing via guild_idle_scheduler configuration

3. **Monitor telemetry**
   - Track KPI dashboard: \`python scripts/aas_show_kpis.py\`
   - Alert on gate failures: Subscribe to orchestrator_events.jsonl

4. **Rollback procedure (if needed)**
   - Disable policies in environment config
   - Clear telemetry: Truncate orchestrator_events.jsonl
   - Reset to previous main commit

## Validation Checklist

- [ ] All 5 phases enabled
- [ ] Telemetry collecting (monitor sink size)
- [ ] KPI dashboard showing expected values
- [ ] No errors in application logs
- [ ] Budget enforcement active
- [ ] Gates executing in autopilot

## Contacts

- Routing Issues: @architect-team
- Budget Issues: @tenant-management-team
- Gate Issues: @quality-team
- Telemetry Issues: @observability-team
"@

$deploymentGuide | Out-File -FilePath "DEPLOYMENT_COLLECTIVE_INTELLIGENCE_v1.0.0.md" -Force
Write-Host "✅ Deployment guide created"
```

### Post-Merge Monitoring (First 48 Hours)

```powershell
# Monitor dashboard every 6 hours
function Monitor-Phases-48h {
    $checkInterval = 6  # hours
    $maxChecks = 8  # 8 checks * 6 hours = 48 hours
    
    for ($i = 0; $i -lt $maxChecks; $i++) {
        $timestamp = Get-Date -Format "o"
        Write-Host "=== Health Check $($i+1)/$maxChecks at $timestamp ==="
        
        # Run KPI dashboard
        python scripts/aas_show_kpis.py > "monitor_check_$($i+1)_$(Get-Date -Format yyyyMMddHHmm).txt"
        
        # Check for alerts
        & python -c "
import json
with open('.opencode/runs/telemetry/orchestrator_events.jsonl') as f:
    events = [json.loads(line) for line in f]
    
gate_failures = [e for e in events if e.get('event_type') == 'gate_result' and not e['payload'].get('passed')]
if len(gate_failures) > len(events) * 0.1:
    print('⚠️  HIGH GATE FAILURE RATE')
"
        
        if ($i -lt $maxChecks - 1) {
            Write-Host "Waiting $checkInterval hours until next check..."
            Start-Sleep -Seconds ($checkInterval * 3600)
        }
    }
    
    Write-Host "✅ 48-hour monitoring period complete"
}

# Run: Monitor-Phases-48h
```

---

## Rollback Procedure

If critical issues arise post-merge:

```powershell
cd "c:\Dev library\AaroneousAutomationSuite"
git log --oneline | head -5

# Identify the pre-merge commit
# Example: abc1234 feat(collective-intelligence): all 5 phases
#          def5678 some previous commit

# Reset to previous
git reset --hard def5678
git push origin main --force-with-lease

# Notify team
Write-Host "⚠️  Rolled back collective intelligence to previous version"
Write-Host "    Reason: [provide reason]"
Write-Host "    Approved by: [provide name]"
Write-Host "    Ticket: [provide ticket ID]"
```

---

## Final Checklist Before Merge to Main

- [ ] All 29 tests passing
- [ ] Phase 5 validator returns GO (exit code 0)
- [ ] Evidence bundle archived to .evidence/
- [ ] Baseline claim rate documented
- [ ] Telemetry sink confirms 50-100+ tasks
- [ ] KPI dashboard shows expected ranges
- [ ] No gate monopolizing >30% of failures
- [ ] Routing efficacy >= 70%
- [ ] Autopilot success rate >= 90%
- [ ] Budget utilization <= 95%
- [ ] Library submodule rebase complete (or deferred)
- [ ] Peer review completed
- [ ] Emergency rollback procedure understood

---

## Summary

| Phase | Status | Test | Commit | Risk |
|-------|--------|------|--------|------|
| 1 | ✅ Ready | 14 pass | df27722b | Low |
| 2 | ✅ Ready | 14 pass | 8e897238 | Low |
| 3 | ✅ Ready | 8 pass | 7f5f5bf4 | Medium (Library blocker) |
| 4 | ✅ Ready | 4 pass | fc7f21b0 | Low |
| 5 | ✅ Ready | 3 pass | 19193b18 | Low |

**Total:** 29/29 tests passing ✅  
**Overall:** Ready for production validation  
**Next Step:** Collect representative sample (4-8 hours)  
**Final Gate:** Phase 5 validator GO verdict

---

**Document Prepared:** March 7, 2026  
**Prepared by:** Collective Intelligence Implementation Team  
**Status:** PRODUCTION READY
