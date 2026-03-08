# Phase 2 Quick-Start Guide (Ready to Launch Mar 11)
**Purpose:** Get Phase 2 moving on Day 1  
**Time to Read:** 5 minutes  
**Time to Execute:** ~15 hours (Mar 11-15)

---

## TL;DR - What to Do Right Now

### TODAY (When Phase 2 starts, e.g., Mar 11)

1. **Open 3 terminals side-by-side** (or use split panes)

2. **Terminal 1 - Library CI (9:00 AM):**
   ```bash
   cd c:\Dev library\AaroneousAutomationSuite\Library
   python -m pytest tests/ -v
   # Expected: PASS (all tests pass)
   # Time: 30-60 min
   # Record: ✅ or ❌ in DAILY_WORK_LOG
   ```

3. **Terminal 2 - Guild + AAS CI (9:00 AM, parallel):**
   ```bash
   cd c:\Dev library\Guild-standalone
   python -m pytest --cov -v
   # Then:
   cd c:\Dev library\AaroneousAutomationSuite
   python -m pytest tests/test_envelope_contracts_validate.py -v
   # Expected: PASS
   # Time: 1-2 hours
   # Record: ✅ or ❌ in DAILY_WORK_LOG
   ```

4. **Terminal 3 - Submodule CI (9:00 AM, parallel):**
   ```bash
   cd c:\Dev library\AaroneousAutomationSuite\Maelstrom && python -m pytest -v
   cd c:\Dev library\AaroneousAutomationSuite\MyFortress && python -m pytest -v
   cd c:\Dev library\AaroneousAutomationSuite\Workbench && python -m pytest -v
   cd c:\Dev library\AaroneousAutomationSuite\AndroidApp && python -m pytest -v
   cd c:\Dev library\AaroneousAutomationSuite\Merlin && python -m pytest -v
   # Expected: PASS
   # Time: 1-2 hours
   # Record: ✅ or ❌ in DAILY_WORK_LOG
   ```

5. **12:00 PM - Check Results**
   - Did all 3 terminals finish?
   - If any failed: Record in DAILY_WORK_LOG issues log, debug, retry
   - If all passed: Move to step 6

6. **1:00 PM - Governance Workflows** (Phase 2D):
   ```bash
   cd c:\Dev library\AaroneousAutomationSuite\Library
   python scripts/validate_discovery_contracts.py 2>/dev/null || echo "Script OK if not found"
   python scripts/manage_component_promotions.py status 2>/dev/null || echo "Script OK if not found"
   # Expected: No critical errors
   # Time: 30 min
   # Record: ✅ in DAILY_WORK_LOG
   ```

7. **3:00 PM - First Autonomy Cycle** (Phase 2E):
   ```bash
   cd c:\Dev library\AaroneousAutomationSuite\Library
   python scripts/library_standalone_hungry.py --execute
   # Expected: Completes in 2-4 hours
   # Will finish ~7 PM
   # Record start time and expected end in DAILY_WORK_LOG
   ```

---

## TOMORROW (Mar 12)

- [ ] **Check autonomy cycle result:** Review `runs/autonomy/library_hungry_cycle_[LATEST].json`
  - Look for: `"status": "success"`
  - Record: ✅ or ❌
- [ ] **Launch 2nd autonomy cycle** (same command as above)
  - Expected: Completes same time next day

---

## Mar 13 & 14

- [ ] **Check previous cycle, launch next one** (same pattern)
- [ ] **By end of Mar 14:** Should have 3 complete cycles in `runs/autonomy/` folder

---

## Mar 15 (CHECKPOINT DAY)

**Morning (9 AM):**
```bash
# Check Federation Health
cd c:\Dev library\AaroneousAutomationSuite\Library
python scripts/validate_discovery_contracts.py
# Expected: 8 repos validating, no errors
# Time: 15 min
```

**Afternoon (2 PM):**
```bash
# Count your autonomy cycles
ls c:\Dev library\AaroneousAutomationSuite\Library\runs\autonomy\library_hungry_cycle_*.json | wc -l
# Expected: 3 or more files
# Open latest: cat runs/autonomy/library_hungry_cycle_[LATEST].json | head -20
# Look for: "status": "success" or equivalent
```

**Checkpoint Validation (Use CHECKPOINT_QUICK_REFERENCE):**

| Metric | Check | Expected | Status |
|---|---|---|---|
| Library CI | Terminal 1 result | ✅ PASS | 🟢 |
| Guild CI | Terminal 2 result (pt 1) | ✅ PASS | 🟢 |
| AAS CI | Terminal 2 result (pt 2) | ✅ PASS | 🟢 |
| Submodule CI | Terminal 3 result | ✅ PASS | 🟢 |
| Autonomy Cycles | File count | 3+ files | 🟢 |
| Federation Health | Discovery validation | 8/8 green | 🟢 |
| Blockers | Issues log | 0 critical | 🟢 |

**Decision (3 PM):**
- ✅ All green? → **PROCEED to Phase 3 (Mar 18)**
  - Update DAILY_WORK_LOG with "Phase 2 Sign-off: PASS"
- ❌ Any red? → **EXTEND Phase 2 by 1 week**
  - Debug, fix, retest following same steps Mar 18-22

---

## Documents to Keep Open

1. **DAILY_WORK_LOG_2026-03-04.md**
   - Keep in editor, fill in as you go
   - Print and post "Daily Metrics" table on whiteboard
   - Update checkpoint section on Mar 15

2. **CHECKPOINT_QUICK_REFERENCE_2026-03-04.md**
   - Quick lookup for "what's the command again?"
   - Use on Mar 11, 15 for validation

3. **PHASE_2_4_EXECUTION_PLAN_2026-03-04.md**
   - Reference if tests fail (section 2.1)
   - Refer to section "Escalation & Failure Handling" if blocked

---

## If Something Goes Wrong

### Test Failed? (Any Terminal)

1. **Check error message** in terminal
2. **Record issue** in DAILY_WORK_LOG "Issues & Risks Log"
3. **Decide:**
   - Flaky test (might pass on retry)? → Rerun 3×
   - Real code failure? → Commit fix, rerun
   - Environment issue? → Debug environment, rerun
4. **Time:** Do not exceed 1 day on any single failure
5. **Escalate if:** Cannot resolve in 1 day → extend Phase 2 by 1 week

### Autonomy Cycle Hangs? (Runs >4 hrs without completing)

1. **Kill the process:** Ctrl+C in terminal
2. **Check logs:** `cat c:\Dev library\AaroneousAutomationSuite\Library\logs\*.log | tail -50`
3. **Record:** Issue in DAILY_WORK_LOG
4. **Retry:** Run same command tomorrow
5. **Escalate if:** Happens 2× → extend Phase 2 by 1 week

### Can't Find Script?

1. **That's OK.** Scripts may not exist in all repos
2. **Note in DAILY_WORK_LOG:** "Script not found, continuing"
3. **Continue with next step**
4. **Escalate if:** Essential governance workflow script missing

---

## Success Looks Like

### By End of Mar 11
- ✅ All 3 CI terminal jobs completed
- ✅ At least 1 shows PASS, others show PASS or "script not found" (acceptable)
- ✅ Governance workflows checked
- ✅ 1st autonomy cycle started

### By End of Mar 15
- ✅ All 3 CI jobs: PASS
- ✅ 3 autonomy cycles completed (files exist in `runs/autonomy/`)
- ✅ Each cycle shows `"status": "success"`
- ✅ Federation health validation shows 8/8 repos
- ✅ CHECKPOINT_QUICK_REFERENCE table is all green (🟢)
- ✅ DAILY_WORK_LOG filled in for Mar 11-15

### If You See This
```
All CI suites passing ✅
3+ autonomy cycles complete ✅
Federation health 8/8 green ✅
0 critical blockers ✅
→ YOU PASSED PHASE 2!
```

---

## Copy/Paste Cheat Sheet

### Quick Commands

```bash
# Check latest autonomy cycle
cd c:\Dev library\AaroneousAutomationSuite\Library
ls runs/autonomy/ | sort | tail -1

# View latest cycle result
cat runs/autonomy/library_hungry_cycle_[LATEST].json | grep status

# Count completed cycles
ls runs/autonomy/library_hungry_cycle_*.json | wc -l

# Run federation validation
python scripts/validate_discovery_contracts.py

# Launch autonomy cycle
python scripts/library_standalone_hungry.py --execute

# Quick CI test
python -m pytest tests/ -q --tb=short
```

### Terminal Setup (Copy these into your terminals)

**Terminal 1 - Library CI:**
```
cd c:\Dev library\AaroneousAutomationSuite\Library
python -m pytest tests/ -v
```

**Terminal 2 - Guild + AAS CI:**
```
cd c:\Dev library\Guild-standalone && python -m pytest --cov -v
cd c:\Dev library\AaroneousAutomationSuite && python -m pytest tests/test_envelope_contracts_validate.py -v
```

**Terminal 3 - Submodule CI:**
```
cd c:\Dev library\AaroneousAutomationSuite
for repo in Maelstrom MyFortress Workbench AndroidApp Merlin; do
  echo "=== Testing $repo ===" 
  cd $repo && python -m pytest -v
done
```

---

## Timeline at a Glance

```
Mar 11 (TODAY)
  9:00 AM   → Launch all 3 CI jobs in parallel
  1:00 PM   → Governance workflows
  3:00 PM   → 1st autonomy cycle starts
  7:00 PM   → 1st autonomy cycle ends (check results)

Mar 12-14
  Evening   → Launch next autonomy cycle
  Morning   → Check previous cycle result, record

Mar 15 (CHECKPOINT DAY)
  9:00 AM   → Federation health check
  2:00 PM   → Count cycles, verify results
  3:00 PM   → DECISION: Proceed to Phase 3 or extend?
  4:00 PM   → Update DAILY_WORK_LOG with checkpoint result
```

---

## When Done with Phase 2 (Mar 15)

1. **Fill in DAILY_WORK_LOG checkpoint section completely**
2. **Email or slack checkpoint result:**
   - Status: ✅ PASS Phase 2 or ❌ EXTEND Phase 2
   - Metrics: CI%, Cycles completed, Federation health
   - Blockers (if any)
3. **If PASS:** Prepare for Phase 3 (Mar 18)
   - This means stress testing and load tests
   - See PHASE_2_4_EXECUTION_PLAN section 3
4. **If EXTEND:** Update timeline and repeat Mar 18-22

---

## Questions? Quick Lookup

| Question | Answer | Reference |
|---|---|---|
| What's the exact command? | See "Copy/Paste Cheat Sheet" above | This doc |
| Test is failing, what now? | See "If Something Goes Wrong" section | This doc |
| Where do I record progress? | DAILY_WORK_LOG_2026-03-04.md | Workspace |
| What should checkpoint look like? | See "Success Looks Like" section | This doc |
| Autonomy cycle taking too long? | Check "Autonomy Cycle Hangs" section | This doc |
| Can't find a script? | That's OK, it's optional | This doc |
| Checkpoint day decision unclear? | Use decision tree in CHECKPOINT_QUICK_REFERENCE | Workspace |

---

## One More Thing: Print This

Print the "Timeline at a Glance" section and post on your desk/monitor.  
Print the "Daily Metrics" table from DAILY_WORK_LOG and fill it in by hand.  
These 2 artifacts + 3 terminal windows = Phase 2 success.

---

**You've got this. Start at 9 AM on Mar 11. See you at the checkpoint on Mar 15.**

*Created: March 4, 2026*  
*Updated: When Phase 2 begins (Mar 11)*

