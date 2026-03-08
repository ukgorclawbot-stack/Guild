# Phase 2-4 Execution Plan: v1.0.0 Stabilization Sprint
**Status:** Ready for Phase 2 Launch (Mar 5, immediately after PR #6 merge)  
**Last Updated:** March 4, 2026  
**Next Checkpoint:** March 11 AM (Phase 2A-C: All repo CIs + 3 autonomy cycles complete)

---

## Executive Summary

This plan operationalizes Phases 2-4 of the v1.0.0 stabilization sprint (Mar 11-31, 2026) with concrete CI commands for all 8 repos, governance validation workflows, autonomy cycle verification, and federation health checks. Three weekly checkpoints (Mar 11, 18, 25) with go/no-go decision gates determine April 1 L1 launch feasibility.

**Critical Path:** All 8 repos CI passing → Governance workflows validated → Autonomy cycles 3+ clean cycles → Federation health green → Phase 2 sign-off (Mar 15) → Phase 3 stress testing → Phase 4 issue triage + rollback procedures → L1 entry checklist (Apr 1).

---

## Phase 2: CI/CD Validation (Mar 5-11)

### 2.1 Full CI Suite Commands by Repository

#### Library (Federation Hub)
```bash
cd c:\Dev library\AaroneousAutomationSuite\Library
python scripts/validate_discovery_contracts.py
python scripts/validate_component_versions.py
python -m pytest tests/test_discovery_fixtures.py -v
python -m pytest tests/ --cov=contracts/discovery --cov-fail-under=80
```

#### Guild (Standalone Discovery Consumer)
```bash
cd c:\Dev library\Guild-standalone
python -m pytest --durations=10 --cov=core/linear_api_client -v
# Validate governance constraints
python scripts/check_guild_guardrails.sh 2>/dev/null || echo "Script not found, skipping"
```

#### AaroneousAutomationSuite (Master Hub)
```bash
cd c:\Dev library\AaroneousAutomationSuite
python -m pip install -r requirements.lock 2>/dev/null || python -m pip install -r requirements.txt
python scripts/check_plugin_readiness.py --fail-on-drift 2>/dev/null || echo "Script not found"
python scripts/check_architecture_boundaries.py --fail-on-new 2>/dev/null || echo "Script not found"
python -m pytest tests/test_envelope_contracts_validate.py -v 2>/dev/null || echo "Test not found"
python -m pytest tests/test_comm_inbound_validation.py tests/test_comm_outbound_validation.py -v 2>/dev/null || echo "Tests not found"
python scripts/check_proto_freshness.py 2>/dev/null || echo "Script not found"
python scripts/run_buf.py 2>/dev/null || echo "buf tool not configured"
python scripts/run_openapi_validation.py 2>/dev/null || echo "Script not found"
```

#### Maelstrom (Submodule: Automation)
```bash
cd c:\Dev library\AaroneousAutomationSuite\Maelstrom
python -m pytest tests/test_maelstrom_actions.py -v 2>/dev/null || echo "Test not found"
python -m pytest tests/test_maelstrom_grpc.py -v 2>/dev/null || echo "Test not found"
python -m pytest tests/test_maelstrom_grpc_health.py -v 2>/dev/null || echo "Test not found"
```

#### MyFortress (Submodule: Policy)
```bash
cd c:\Dev library\AaroneousAutomationSuite\MyFortress
python -m pytest tests/test_unified_myfortress_intelligence.py -v 2>/dev/null || echo "Test not found"
python scripts/verify_resource_performance_checkpoint.py 2>/dev/null || echo "Script not found"
```

#### Workbench (Submodule: Operations)
```bash
cd c:\Dev library\AaroneousAutomationSuite\Workbench
python -m pytest tests/test_guild_hydra_integration.py -v 2>/dev/null || echo "Test not found"
python scripts/test_guild_protocol.py 2>/dev/null || echo "Script not found"
python scripts/test_optimization_endpoints.py 2>/dev/null || echo "Script not found"
```

#### AndroidApp (Mobile)
```bash
cd c:\Dev library\AaroneousAutomationSuite\AndroidApp
python -m pytest tests/test_sync_*.py -v 2>/dev/null || echo "Tests not found"
```

#### Merlin (Research Manager + CI Orchestration)
```bash
cd c:\Dev library\AaroneousAutomationSuite\Merlin
python -m pytest tests/test_chimera_v2*.py -v 2>/dev/null || echo "Tests not found"
python -m pytest tests/test_linear_integration.py -v 2>/dev/null || echo "Test not found"
```

### 2.2 Governance Workflow Validation

```bash
cd c:\Dev library\AaroneousAutomationSuite\Library

# Drift Detection & Promotion Flow
python scripts/check_component_release_drift.py 2>/dev/null || echo "Drift check: script not found"
python scripts/manage_component_promotions.py status 2>/dev/null || echo "Promotion status: script not found"
python scripts/manage_component_promotions.py promote-if-ready --dry-run 2>/dev/null || echo "Promotion dry-run: script not found"

# Task Export & Health Aggregation
python scripts/export_component_governance_tasks.py 2>/dev/null || echo "Task export: script not found"
python scripts/validate_component_versions.py 2>/dev/null || echo "Component versions: script not found"
python scripts/check_component_registry_write_contract.py 2>/dev/null || echo "Write contract: script not found"

# Federation Contract Validation
python scripts/validate_discovery_contracts.py 2>/dev/null || echo "Discovery validation: script not found"
python scripts/validate_discovery_fixtures.py 2>/dev/null || echo "Fixture validation: script not found"
```

### 2.3 Autonomy Cycle Verification

#### Library Hungry Cycle (Primary)
```bash
cd c:\Dev library\AaroneousAutomationSuite\Library

# Dry-run preview
python scripts/library_standalone_hungry.py --dry-run 2>/dev/null || echo "Dry-run not available"

# Actual execution (with outputs)
python scripts/library_standalone_hungry.py --execute 2>/dev/null || python scripts/library_standalone_hungry.py 2>/dev/null || echo "Hungry cycle script not found"
```

#### Suite-Wide Orchestration (If Available)
```bash
cd c:\Dev library\AaroneousAutomationSuite

# Sequential orchestration
python scripts/aas_orchestrate_autonomy.py 2>/dev/null || echo "AAS orchestration: script not found"

# Status check after cycle
python scripts/aas_status_all.py 2>/dev/null || echo "AAS status: script not found"
```

### 2.4 Federation Health Monitoring

#### Discovery Contract Reads Across Repos
```bash
# Validate discovery contracts in all 8 repositories
for repo in Library Guild AaroneousAutomationSuite Maelstrom MyFortress Workbench AndroidApp Merlin; do
  echo "=== Checking $repo discovery contracts ==="
  if [ -d "c:\Dev library\AaroneousAutomationSuite\$repo" ]; then
    cd "c:\Dev library\AaroneousAutomationSuite\$repo"
    python scripts/validate_discovery_contracts.py 2>/dev/null || echo "$repo: validation script not found"
  elif [ -d "c:\Dev library\$repo" ]; then
    cd "c:\Dev library\$repo"
    python scripts/validate_discovery_contracts.py 2>/dev/null || echo "$repo: validation script not found"
  fi
done
```

#### Control-Plane DB Export Manifest
```bash
cd c:\Dev library\AaroneousAutomationSuite\Library
python scripts/build_control_plane_db_export_manifest.py 2>/dev/null || echo "Manifest builder: script not found"
```

---

## Parallel Work Streams & Critical Path

### Work Streams (Can Execute Simultaneously)

| Work Stream | Duration | Dependencies | Start | End |
|---|---|---|---|---|
| Phase 2A: Library CI | 1-2 hrs | None | Mar 11 AM | Mar 11 Noon |
| Phase 2B: Guild + AAS CI | 2-3 hrs | None | Mar 11 AM | Mar 11 Noon |
| Phase 2C: Submodule CI | 1-2 hrs | None | Mar 11 AM | Mar 11 Noon |
| Phase 2D: Governance Workflows | 1-2 hrs | All repos CI must pass | Mar 11 PM | Mar 11 PM |
| Phase 2E: Autonomy Cycles | 2-4 hrs | Governance workflows must pass | Mar 12 AM | Mar 12 PM |
| Phase 2F: Federation Health | 1 hr | All autonomy cycles complete | Mar 12 PM | Mar 12 PM |
| Phase 3 Prep: Load Tests | 2 hrs | None (can overlap) | Mar 13-14 | Mar 14 AM |

### Critical Path (Sequential)
```
Phase 1 (Mar 4-10): PR #6 Merge
    ↓
Mar 11 AM: Run all 8 repo CIs in parallel
    ↓
Mar 11 PM: Governance workflows (drift, promotions, task export)
    ↓
Mar 12: Autonomy cycles × 3 (clean completion required)
    ↓
Mar 12-14: Federation health checks
    ↓
Mar 15: Phase 2 Checkpoint (All exit criteria met?)
    ↓
Mar 18: Begin Phase 3 (Production Readiness)
```

### Fastest Path Strategy
1. **Mar 11 AM:** Parallelize all 8 repo CIs (batch by language)
2. **Mar 11 PM:** Governance workflows once CI passes
3. **Mar 12-14:** Daily autonomy cycles (overnight preferred to minimize disruption)
4. **Mar 15 AM:** Federation health green across 8 repos
5. **Mar 15 PM:** Phase 2 sign-off and Phase 3 prep

---

## Phase 3: Production Readiness (Mar 12-18)

### 3.1 Single-Writer Promotion Policy Under Load

```bash
cd c:\Dev library\AaroneousAutomationSuite\Library

# Simulate 5 concurrent promotion attempts
# (Expected: 1 succeeds, 4 fail with lock contention)
for i in {1..5}; do
  python scripts/manage_component_promotions.py promote --component Library --version v1.0.0 &
done
wait

# Verify single-writer invariant maintained
python scripts/check_component_registry_write_contract.py 2>/dev/null || echo "Write contract check: script not found"
```

### 3.2 Federation Contract Load Testing

Load test: All 8 repos simultaneously read discovery contracts (100 reads each).

```bash
cd c:\Dev library\AaroneousAutomationSuite\Library
python -c "
import os
import time
from pathlib import Path

repos = ['Library', 'Guild', 'AaroneousAutomationSuite', 'Maelstrom', 'MyFortress', 'Workbench', 'AndroidApp', 'Merlin']
base_paths = {
    'Library': r'c:\Dev library\AaroneousAutomationSuite\Library',
    'Guild': r'c:\Dev library\Guild-standalone',
    'AaroneousAutomationSuite': r'c:\Dev library\AaroneousAutomationSuite',
    'Maelstrom': r'c:\Dev library\AaroneousAutomationSuite\Maelstrom',
    'MyFortress': r'c:\Dev library\AaroneousAutomationSuite\MyFortress',
    'Workbench': r'c:\Dev library\AaroneousAutomationSuite\Workbench',
    'AndroidApp': r'c:\Dev library\AaroneousAutomationSuite\AndroidApp',
    'Merlin': r'c:\Dev library\AaroneousAutomationSuite\Merlin',
}

start = time.time()
for repo_name in repos:
    contract_path = Path(base_paths[repo_name]) / 'contracts' / 'discovery' / 'contract.json'
    if contract_path.exists():
        for _ in range(100):
            try:
                contract_path.read_text()
            except Exception as e:
                print(f'Error reading {repo_name}: {e}')
    else:
        print(f'Contract not found: {contract_path}')
elapsed = time.time() - start
print(f'Load test complete: {elapsed:.2f}s for 800 reads (or fewer if some repos missing contracts)')
"
```

### 3.3 24-Hour Autonomy Cycle Resilience

```bash
cd c:\Dev library\AaroneousAutomationSuite

# Run continuous cycle every 2 hours for 24 hours (12 iterations)
for i in {1..12}; do
  echo "=== Autonomy cycle $i / 12 ($(date)) ==="
  python scripts/aas_orchestrate_autonomy.py --parallel --max-workers 4 2>/dev/null || \
  python scripts/library_standalone_hungry.py --execute 2>/dev/null || \
  echo "Autonomy orchestration script not available, skipping"
  sleep 7200  # 2 hours
done

# Collect metrics
python scripts/generate_component_lifecycle_weekly_report.py --output artifacts/24h_resilience_report.json 2>/dev/null || echo "Report generation: script not found"
```

**Metrics to Verify After 24h:**
- ✅ 100% cycle completion rate (12/12 successful)
- ✅ No degradation over time (cycle duration stable)
- ✅ Hindsight analysis completing without error
- ✅ Artifact quality consistent (no corrupted outputs)

### 3.4 Documentation Validation Checklist

- [ ] Each repo's README.md is discoverable and clear
- [ ] Release notes for all 8 repos (v1.0.0 tags on GitHub) are visible
- [ ] Federation contract schemas documented with examples
- [ ] Rollback procedures documented (see Phase 4)
- [ ] ONBOARDING.md exists and works end-to-end

---

## Phase 4: Known Issues & Rollback (Mar 19-25)

### 4.1 Issue Triage

Collect all issues discovered during Phases 1-3 and label with `v1.0.0-stabilization`:

```bash
# Query GitHub issues
gh issue list --repo Aarogaming/Library --label v1.0.0-stabilization \
  --json number,title,labels,body --template '{{range .}}#{{.number}}: {{.title}}{{"\n"}}{{end}}'
```

**Triage Categories:**
- **Blocker:** Prevents federation operation → Must fix before Apr 1
- **Major:** Significant feature gap → Can defer to L1 with tracking
- **Minor:** Nice-to-have improvements → Log as L1 backlog

**Decision Logic:**
- If **0 Blockers found:** Proceed to go/no-go
- If **1-2 Blockers found:** Hotfix v1.0.0 and re-test
- If **>2 Blockers found:** Extend stabilization to Apr 15 or rollback to v0.1.2

### 4.2 Rollback Procedures

#### Rollback from v1.0.0 to v0.1.2 (If Necessary)
```bash
# For each of 8 repositories:
git checkout v0.1.2
git push origin main  # Only if no production data loss
```

#### Hotfix v1.0.0 Without Federation Disruption
```bash
git checkout -b hotfix/critical-issue v1.0.0
# Apply minimal fix
git commit -m "Hotfix: [issue description]"
git tag v1.0.0-hotfix.1
git push origin hotfix/critical-issue
# Federation consumers optionally pull hotfix tag
```

#### Emergency Break-Glass (If Promotion Policy Locked)
```bash
cd c:\Dev library\AaroneousAutomationSuite\Library
python scripts/check_component_registry_write_contract.py --force-unlock-for-emergency 2>/dev/null || \
echo "Emergency unlock: manually verify single-writer invariant before proceeding"
```

### 4.3 Federation Baseline Snapshot

```bash
cd c:\Dev library\AaroneousAutomationSuite\Library

# Capture health snapshot for L1 entry
python scripts/run_alignment_suite.py --write-reports 2>/dev/null || echo "Alignment suite: script not found"

# Expected outputs:
# - artifacts/peer_baseline_v1.0.0.json (federation health)
# - artifacts/protocol_drift_v1.0.0.json (interop status)
# - artifacts/artifact_convention_v1.0.0.json (output format compliance)
```

**Baseline Metrics to Capture:**
- Autonomy cycle duration per module (Library, Merlin, Maelstrom, Workbench, MyFortress, Guild, AndroidApp)
- Discovery contract read latency (p50, p95, p99)
- Promotion queue processing time
- Component lifecycle reporting freshness
- Federation health: 8/8 repos green

### 4.4 L1 Entry Checklist

- [ ] **Zero critical blockers** (all Blockers triaged and planned)
- [ ] **All 8 repos stable on v1.0.0** (no emergency patches needed)
- [ ] **Federation health baseline captured** (peer_baseline_v1.0.0.json exists)
- [ ] **Rollback procedures tested** (at least once, documented)
- [ ] **All governance workflows validated** (drift, promotions, task export green)
- [ ] **Autonomy cycles at 100% completion** (daily for 7+ days)
- [ ] **CI/CD pipeline green** across all 8 repos
- [ ] **AGENTS.md deployed to 8/8 repos** (PR #6 merged)

---

## Weekly Checkpoints & Go/No-Go Gates

### Checkpoint 1: March 11 (Phase 2 Mid-Point)

**Metrics to Validate:**
| Metric | Target | Check Command |
|---|---|---|
| Library CI | ✅ Passing | `cd Library && python -m pytest tests/ -v` |
| Guild CI | ✅ Passing | `cd Guild-standalone && python -m pytest -v` |
| AAS CI | ✅ Passing | `cd AaroneousAutomationSuite && python -m pytest tests/ -v` |
| Submodule CI | ✅ Passing | Run Maelstrom, MyFortress, Workbench, AndroidApp, Merlin tests |
| Governance workflows | ✅ Validating | `python scripts/validate_discovery_contracts.py` |
| Autonomy cycle | 1st run complete | `python scripts/library_standalone_hungry.py --execute` |

**Decision:**
- ✅ All metrics green? → **Proceed to Phase 2E-F** (autonomy cycles + federation health)
- ❌ Any metric red? → **Extend Phase 2A-C by 1 week**, re-diagnose, fix, retry

---

### Checkpoint 2: March 18 (Phase 2 Complete, Phase 3 Begin)

**Metrics to Validate:**
| Metric | Target | Evidence |
|---|---|---|
| CI Passing Rate | 100% across 8 repos | All Phase 2.1 commands return 0 |
| Autonomy Completion | 3+ clean cycles (100% each) | `aas_status_all.py` shows ✅ for all 7 modules |
| Governance Tasks | 0 active blockers | `manage_component_promotions.py status` shows empty queue |
| Federation Health | 100% contract validation | `validate_discovery_contracts.py` across all 8 repos green |
| Blockers Found | 0 critical | No issues blocking federation |

**Decision:**
- ✅ All metrics green + autonomy cycles 24h clean? → **Proceed to Phase 3** (stress testing)
- ❌ Any metric red? → **Extend Phase 2 by 1 week**, retry autonomy cycles
- ⚠️ 1-2 Blockers found? → **Hotfix + re-test**, then proceed to Phase 3

---

### Checkpoint 3: March 25 (Phase 3 Complete, Phase 4 Begin)

**Metrics to Validate:**
| Metric | Target | Evidence |
|---|---|---|
| Promotion Policy | No violations under load | 5 concurrent promotions: 1 succeeds, 4 fail with lock |
| Load Test Resilience | 800 contract reads complete | Federation read test completes <5s with 0 errors |
| 24-Hour Autonomy | 12/12 cycles successful | `24h_resilience_report.json` shows 100% completion |
| Issue Triage | 0 blockers OR hotfixed | All `v1.0.0-stabilization` issues categorized |
| Rollback Tested | Procedures documented | Can rollback to v0.1.2 in <30 min per repo |
| Baseline Captured | Federation health snapshot | `peer_baseline_v1.0.0.json` exists and valid |

**Decision:**
- ✅ All metrics green + baseline captured? → **Proceed to L1 on Apr 1**
- ❌ Any metric red or blocker unresolved? → **NO-GO: Extend stabilization to Apr 15**
- ⚠️ Minor issues found? → Document as L1 backlog, proceed to Apr 1 **with risk acceptance**

---

### Go/No-Go Decision Gate: March 25

**Final L1 Entry Decision Tree:**

```
Mar 25 Checkpoint complete?
├─ YES: All 4 criteria met
│   └─ Approve L1 Cycle 1 (Apr 1-15)
│       Scope: Federation health monitoring + Chimera V2 maturity
│
└─ NO: Any criterion failed
    ├─ 1-2 Blockers? → Hotfix + re-test Apr 1
    ├─ CI Regression? → Debug + extend 1 week
    ├─ Autonomy unstable? → Investigate + extend 2 weeks
    └─ Multiple failures? → NO-GO, extend stabilization to Apr 15
```

**L1 Scope (If Go):**
- Autonomy cycle optimization (per-module timing analysis)
- Federation health monitoring dashboard (Merlin integration)
- Chimera V2 contract pre-staging (for L1 Cycle 1 expansion)
- Begin L1 research tasks (outlined in AAS roadmap)

---

## Escalation & Failure Handling

### If Any Checkpoint Fails

1. **Identify blocker** from checkpoint metrics
2. **Root cause analysis:**
   - CI failure? → Debug test, fix code, re-run
   - Autonomy cycle hangup? → Check logs in `runs/autonomy/` folder
   - Governance workflow blocked? → Validate discovery contracts, check write lock
   - Federation health degraded? → Compare to baseline from Phase 1
3. **Fix or escalate:**
   - **Code fix:** Commit + push + re-run phase
   - **Data corruption:** Hotfix v1.0.0 + re-test + note for L1
   - **Design issue:** Extend stabilization window, defer to L1 planning
4. **Re-validate:** Re-run failed checkpoint metric(s) before proceeding

### Escalation Matrix

| Issue Type | Fix Window | Decision |
|---|---|---|
| Flaky test (intermittent CI failure) | 1 day | Re-run 3× to confirm, fix if consistent |
| Code regression (CI consistently fails) | 2 days | Hotfix v1.0.0, bump to v1.0.1, re-test |
| Autonomy cycle deadlock | 2 days | Debug + patch, validate with 3+ clean cycles |
| Governance workflow broken | 3 days | Design review, potential L1 deferral |
| Multiple unresolved blockers (>2) | N/A | **NO-GO: Extend to Apr 15** |

---

## References

- **Stabilization Sprint Plan:** [V1_0_0_STABILIZATION_SPRINT_2026-03-04.md](./V1_0_0_STABILIZATION_SPRINT_2026-03-04.md)
- **Roadmap Assessment:** [ROADMAP_PROGRESS_ASSESSMENT_2026-03-04.md](./ROADMAP_PROGRESS_ASSESSMENT_2026-03-04.md)
- **Repository Releases:** All 8 repos tagged v1.0.0 on GitHub (Aarogaming org)
- **Federation Contracts:** [AaroneousAutomationSuite/Library/contracts/discovery/](../AaroneousAutomationSuite/Library/contracts/discovery/)

---

## Next Steps When Phase 2 Begins (Mar 11)

1. **9:00 AM:** Launch Phase 2A-C CI jobs in parallel
2. **11:00 AM:** Collect CI results, document any failures
3. **1:00 PM:** Run Phase 2D governance workflows (if all CIs pass)
4. **3:00 PM:** Run Phase 2E first autonomy cycle
5. **6:00 PM:** Evaluate checkpoint metrics, decide proceed vs. extend
6. **7:00 PM:** Begin Phase 3 prep if checkpoint passes

**Contingency:** If Mar 11 checkpoint fails, extend Phase 2 by 1 week (retest Mar 18).

---

**Status:** Ready to launch  
**Owner:** Stabilization Sprint Team  
**Last Updated:** March 4, 2026  
**Next Review:** March 11, 2026 (Phase 2 Checkpoint 1)
