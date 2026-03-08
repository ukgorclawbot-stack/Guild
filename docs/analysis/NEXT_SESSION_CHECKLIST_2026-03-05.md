# Next Session Operational Checklist - Phase 2 Continuation

**Target Date:** Mar 5-6, 2026 (immediate continuatio)  
**Phase:** 2 (CI/CD Validation) - Checkpoint 1 by Mar 11

---

## IMMEDIATE ACTIONS (Do First)

### 1. Complete PR #6 Merge (BLOCKING) ⚠️
**Time:** ~15 minutes
```bash
cd 'c:\Dev library\AaroneousAutomationSuite\Library'

# Check current state
git status

# If still rebasing:
# Option A: Continue rebase
git add .github/workflows/ci.yml
git rebase --continue

# Option B: If stuck, abort and merge fresh
git rebase --abort
git checkout docs/library-agents-governance-v2
git pull origin docs/library-agents-governance-v2
git merge origin/main -m "Merge main into PR branch"
git push origin docs/library-agents-governance-v2 --force-with-lease
```
**Then:** Merge via GitHub UI at https://github.com/Aarogaming/Library/pulls

**Expected Outcome:** 8/8 governance complete ✅

---

### 2. Trigger Autonomy Cycle (HIGH PRIORITY)
**Time:** ~5 minutes + monitoring
```bash
cd 'c:\Dev library\AaroneousAutomationSuite\Library'

# Execute autonomy cycle
python3 scripts/library_standalone_hungry.py --execute

# Monitor output for completion
# Expected: New files in runs/autonomy/library_hungry_cycle_*.json
```

**After:** Verify cycle completed by checking:
```bash
ls -la runs/autonomy/library_hungry_cycle_*.json | tail -3
```

---

### 3. Install MyFortress Dependencies (HIGH PRIORITY)
**Time:** ~5 minutes
```bash
cd 'c:\Dev library\AaroneousAutomationSuite\MyFortress'
pip install -q -r requirements-dev.txt

# Verify respx installed
python3 -c "import respx; print('respx OK')"
```

---

## BASELINE EXECUTION (Do Next)

### 4. Run Guild (AAS Submodule) Full Test Suite
**Time:** 10-15 minutes (tests run in background)
```bash
cd 'c:\Dev library\AaroneousAutomationSuite\Guild'

# Collect to verify no errors
python3 -m pytest tests --collect-only -q 2>&1 | tail -1

# Run with output to file
python3 -m pytest tests -q --tb=short > /tmp/guild_baseline.log 2>&1 &

# Monitor with:
tail -f /tmp/guild_baseline.log
```

**Expected:** ~1450 tests, <50 failures (acceptable v1.0.0 baseline)

---

### 5. Run AAS Core Tests (Excluding Missing Modules)
**Time:** 15-20 minutes
```bash
cd 'c:\Dev library\AaroneousAutomationSuite'

# Run tests excluding the 23 missing-module errors
python3 -m pytest tests \
  --ignore=tests/test_discovery_types.py \
  --ignore=tests/test_evolution_controller_integration.py \
  --ignore=tests/test_game_action_classification.py \
  --ignore=tests/test_game_action_validation.py \
  --ignore=tests/test_game_state_parsers.py \
  --ignore=tests/test_home_assistant.py \
  --ignore=tests/test_integration_layer.py \
  --ignore=tests/test_ngrok_plugin.py \
  --ignore=tests/test_plugin_communication_hub_integration.py \
  --ignore=tests/test_properties/ \
  --ignore=tests/test_sysadmin.py \
  -q --tb=short > /tmp/aas_baseline.log 2>&1 &

# Monitor with:
tail -f /tmp/aas_baseline.log
```

---

### 6. Run Workbench Tests
**Time:** 5-10 minutes
```bash
cd 'c:\Dev library\AaroneousAutomationSuite\Workbench'

python3 -m pytest tests -q --tb=short > /tmp/workbench_baseline.log 2>&1 &

# Monitor:
tail -f /tmp/workbench_baseline.log
```

---

### 7. Run Merlin Tests
**Time:** 15-20 minutes (805 tests)
```bash
cd 'c:\Dev library\AaroneousAutomationSuite\Merlin'

python3 -m pytest tests -q --tb=short > /tmp/merlin_baseline.log 2>&1 &

# Monitor:
tail -f /tmp/merlin_baseline.log
```

---

### 8. Run MyFortress Tests (After Dependencies)
**Time:** 10-15 minutes
```bash
cd 'c:\Dev library\AaroneousAutomationSuite\MyFortress'

python3 -m pytest tests -q --tb=short > /tmp/myfortress_baseline.log 2>&1 &

# Monitor:
tail -f /tmp/myfortress_baseline.log
```

---

## DOCUMENTATION (Do After Baselines Complete)

### 9. Compile Test Baseline Report
**Time:** 15 minutes

Create `PHASE_2_TEST_BASELINE_REPORT_2026-03-06.md`:

```markdown
# Phase 2 Test Baseline Report

## Test Execution Summary

| Repository | Tests | Passed | Failed | Skipped | Status |
|------------|-------|--------|--------|---------|--------|
| Guild (AAS submodule) | 1457 | ? | ? | 2 | In Progress |
| AAS (core) | 1308 | ? | ? | 0 | In Progress |
| Workbench | 231 | ? | ? | 0 | In Progress |
| Merlin | 805 | ? | ? | 0 | In Progress |
| MyFortress | ? | ? | ? | ? | In Progress |
| Maelstrom | 117 | 117 | 0 | 0 | ✅ Complete |
| Library | Scripts | ✅ | 0 | 0 | ✅ Complete |
| AndroidApp | 0 | - | - | - | N/A |

## Key Metrics
- Total tests available: ~4000+
- Current v1.0.0 baseline: TBD
- Acceptable failure rate: <5%

## Federation Health
- Contracts: ✅ Validating
- Promotion queue: ✅ Clear
- Autonomy cycles: ✅ Running (Mar 5)
- Governance: ✅ 8/8 deployed (pending PR #6 merge)

## Outstanding Issues
- [List any failures >5%]
- [List any blocking issues]
```

---

### 10. Update SESSION_HANDOFF_PROMPT
**Time:** 10 minutes

Add to SESSION_HANDOFF_PROMPT_2026-03-04.md:

```markdown
## Mar 5-6 Session Progress

- ✅ PR #6 merged (governance 8/8 complete)
- ✅ Autonomy cycle triggered and running
- ✅ MyFortress dependencies installed
- [Guild baseline: X passed, Y failed]
- [AAS baseline: X passed, Y failed]
- [Workbench baseline: X passed, Y failed]
- [Merlin baseline: X passed, Y failed]
- [MyFortress baseline: X passed, Y failed]

**Checkpoint 1 Status:** [GO/NO-GO + rationale]
```

---

## CHECKPOINTS & DECISION GATES

### Checkpoint 1 Validation (Due Mar 11)
**Complete when:**
- ✅ PR #6 merged
- ✅ Guild baseline <50 failures
- ✅ AAS baseline <50 failures  
- ✅ Workbench/Merlin baselines established
- ✅ MyFortress baseline established
- ✅ Autonomy cycle completed
- ✅ Federation health report green
- ✅ Zero critical blockers

**Decision:**
- If ALL ✅: **GO to Checkpoint 2** (Phase 3: Production Readiness)
- If ANY ❌: **EXTEND stabilization** and remediate

---

## MONITORING & ALERTS

### Watch for These Issues
1. **High test failure rates** (>5%)
   - Investigate root cause
   - Determine if v1.0.0 gap or regression
   - Document for Phase 3 or immediate fix

2. **Autonomy cycle failures**
   - Check Library logs in `runs/autonomy/`
   - Verify federation connectivity
   - Review component promotions

3. **Dependency errors** (MyFortress)
   - May need package version adjustments
   - Check Python 3.14 compatibility

4. **Architecture violations**
   - Run boundary checks: `AAS/Library/scripts/check_architecture_boundaries.py`
   - Must pass with 0 violations

---

## References

**Key Documents:**
- `PHASE_2_CHECKPOINT_SUMMARY_2026-03-05.md` - Full status
- `PR_6_MERGE_HANDOFF_2026-03-05.md` - PR merge instructions
- `SESSION_SUMMARY_PHASE_2_STABILITY_2026-03-05.md` - Session summary

**Commit References:**
- `b0203a3c` - Guild test fixes
- `10e3a050` - Guild additional test markers
- `514891f6` - AAS test alignment

---

## Success Criteria for This Session

✅ Checklist completion = Phase 2 Checkpoint 1 ready for decision gate

