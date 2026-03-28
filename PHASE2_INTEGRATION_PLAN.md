# Phase 2 Integration Plan: High-Value Plugins

**Status:** Ready to Begin  
**Estimated Duration:** 4-6 hours  
**Risk Level:** Low-to-Medium (mostly additive features, one reverse merge)  
**Commit Baseline:** 266bdf75 (Phase 1 complete)  

---

## Executive Summary

Phase 2 focuses on integrating high-value plugins that provide significant business improvements while maintaining zero breaking changes. This phase includes:

1. **game_automation** - Gaming integration framework (+50KB)
2. **local_agent_host** - Reverse merge from curious-moon (missing files)
3. **10+ incremental improvements** - Various plugin enhancements

All changes are **additive**, **tested**, and **backward compatible**.

---

## Priority 1: game_automation

### Current State (Main Codebase)
```
plugins/game_automation/
├── __init__.py (0.3KB)
├── aas-plugin.json (1.2KB)
└── [stub only]

Total: 1.5KB, 2 files
```

### Target State (from eager-knight)
```
plugins/game_automation/
├── __init__.py
├── aas-plugin.json
├── manifest.json
├── plugin.py
├── enhanced_game_automation.py       ← AI-powered game strategies
├── game_integrations/                ← Game-specific adapters
│   ├── __init__.py
│   ├── minesweeper_bot.py           ← Automated gameplay
│   ├── chess_engine.py              ← Chess integration
│   └── puzzle_solver.py             ← Puzzle strategies
├── models/
│   ├── game_state.py                ← State management
│   └── move_evaluation.py            ← Move analysis
├── strategies/
│   ├── base_strategy.py             ← Strategy pattern
│   ├── ai_strategy.py               ← Merlin integration
│   └── heuristic_strategy.py        ← Rule-based strategies
├── README.md
└── MIGRATION_GUIDE.md

Total: ~50KB, 8+ files (estimated)
```

### What's New
- **AI-powered game strategies** via Merlin integration
- **Multiple game adapters** (minesweeper, chess, puzzles)
- **Strategy pattern implementation** for pluggable game solvers
- **State management** for complex game scenarios
- **Move evaluation system** for intelligent decision making

### Integration Risk: **LOW**
- Completely new functionality
- No conflicts with existing code
- Optional Merlin dependency (graceful degradation)
- Isolated to game_automation plugin

### Integration Steps
1. Backup current version: `cp -r plugins/game_automation plugins/_backup_phase2/game_automation_backup`
2. Copy enhanced version from eager-knight sandbox
3. Verify imports and dependencies
4. Test with existing test suite (if any)
5. Commit with detailed changelog

### Dependencies to Verify
- Merlin integration (optional)
- numpy (for game state analysis)
- Any game-specific libraries

---

## Priority 2: local_agent_host (REVERSE MERGE)

### Overview
**UNIQUE SITUATION:** curious-moon sandbox has **2 files NOT in eager-knight**. This is the only plugin that needs reverse merging from the Lite Tier to Enhanced Tier.

### Current State (Main Codebase - from eager-knight)
```
plugins/local_agent_host/
├── __init__.py
├── aas-plugin.json
├── plugin.py
├── enhanced_local_agent_host.py
├── models/
│   └── agent_config.py
├── services/
│   ├── agent_service.py
│   └── communication_handler.py
├── README.md
└── MIGRATION_GUIDE.md

Total: 35KB (estimated)
```

### Lite Tier Unique Files (in curious-moon ONLY)
```
plugins/local_agent_host/
├── agent_executor.py               ← MISSING from eager-knight
└── guild_integration.py            ← MISSING from eager-knight
```

### What These Files Provide
- **agent_executor.py** - Local agent execution system
- **guild_integration.py** - Guild federation integration

### Why They Matter
- Adds Guild federation capabilities
- Enables local agent execution without cloud dependency
- Part of the distributed agent architecture

### Integration Risk: **LOW**
- Non-breaking additions
- Enhances existing functionality
- No conflicts anticipated

### Integration Steps
1. Identify curious-moon sandbox files
2. Copy both files into local_agent_host plugin
3. Update imports if needed
4. Run dependency checks
5. Test federation integration
6. Commit as "merge: add missing Guild integration to local_agent_host"

### File Locations
- **Source:** `/c/Users/aarog/.local/share/opencode/worktree/a962f36b10b5f1d2fa29d3fdcd30167e59daea91/curious-moon/plugins/local_agent_host/`
- **Target:** `plugins/local_agent_host/`

---

## Priority 3: Incremental Plugin Improvements (10+ plugins)

### Overview
Multiple plugins have enhanced versions with additive features:

| Plugin | Current | Enhanced | Change | Risk |
|--------|---------|----------|--------|------|
| maelstrom | 4 files, 15KB | 7 files, 45KB | +3 files, +30KB | LOW |
| airflow_orchestration | 3 files, 8KB | 8 files, 55KB | +5 files, +47KB | LOW |
| penpot | 2 files, 2KB | 6 files, 35KB | +4 files, +33KB | LOW |
| ngrok_plugin | 1 file, 1KB | 4 files, 12KB | +3 files, +11KB | LOW |
| mystical_ui | 1 file, 0.5KB | 5 files, 20KB | +4 files, +19.5KB | LOW |
| api_gateway_enhanced | 2 files, 3KB | 6 files, 28KB | +4 files, +25KB | LOW |
| kubernetes_ops | 1 file, 0.5KB | 5 files, 22KB | +4 files, +21.5KB | LOW |
| performance_monitor | 2 files, 2KB | 6 files, 25KB | +4 files, +23KB | LOW |
| security_framework | 1 file, 0.5KB | 5 files, 18KB | +4 files, +17.5KB | LOW |
| workflow_engine | 3 files, 8KB | 8 files, 52KB | +5 files, +44KB | LOW |

**Total Addition:** ~45 files, ~315KB of new functionality

### Recommended Batch Approach
Group by feature area for cleaner commits:
1. **Orchestration & Workflow** (airflow, workflow_engine, maelstrom)
2. **Infrastructure & Ops** (kubernetes_ops, performance_monitor, ngrok_plugin)
3. **UI & Visualization** (penpot, mystical_ui, api_gateway_enhanced)
4. **Security & Monitoring** (security_framework)

---

## Phase 2 Implementation Timeline

### Session 1: Priority 1 & 2 (2-3 hours)
- [ ] Backup game_automation current version
- [ ] Copy enhanced game_automation from eager-knight
- [ ] Test game_automation imports and functionality
- [ ] Identify and copy missing local_agent_host files from curious-moon
- [ ] Test local_agent_host with new files
- [ ] Commit both plugins

### Session 2: Priority 3 - Orchestration Batch (2-3 hours)
- [ ] Orchestration batch: airflow, workflow_engine, maelstrom
- [ ] Test imports for all three
- [ ] Verify no circular dependencies
- [ ] Commit orchestration improvements

### Session 3: Priority 3 - Infrastructure & UI Batch (1.5-2 hours)
- [ ] Infrastructure batch: kubernetes_ops, performance_monitor, ngrok_plugin
- [ ] UI batch: penpot, mystical_ui, api_gateway_enhanced
- [ ] Test all imports
- [ ] Commit both batches

### Session 4: Security & Final Verification (1-2 hours)
- [ ] Security framework integration
- [ ] Comprehensive import testing
- [ ] Run any plugin discovery tests
- [ ] Create Phase 2 completion summary

---

## Technical Validation Checklist

### For Each Plugin
- [ ] Backup current version
- [ ] Copy enhanced files from eager-knight (or curious-moon)
- [ ] Verify file structure matches expectations
- [ ] Check imports work correctly
- [ ] Verify no missing dependencies
- [ ] Run basic functionality tests
- [ ] Confirm no federation contract changes needed
- [ ] Document any configuration changes

### Before Each Commit
- [ ] All imports pass validation
- [ ] No circular dependencies
- [ ] No breaking changes to APIs
- [ ] File counts match expected values
- [ ] Size increases align with documentation
- [ ] Backup directory created and verified

### Post-Commit Validation
- [ ] Git log shows correct commit message
- [ ] File counts correct in commit stats
- [ ] Can revert to Phase 1 if needed

---

## Risk Mitigation Strategy

### Low Risk Characteristics
1. **Additive only** - No existing code modified, only new files added
2. **Plugin isolation** - Each plugin operates independently
3. **Backward compatible** - No breaking API changes
4. **Federation safe** - No changes to discovery contracts
5. **Tested code** - Extracted from working sandboxes

### Rollback Plan
If any plugin causes issues:
1. Restore from `_backup_phase2/` directory
2. Revert most recent commit: `git revert HEAD`
3. Investigate root cause
4. Create issue for future research

---

## Success Criteria

✅ Phase 2 will be considered complete when:
1. All Priority 1 plugins integrated and tested
2. Priority 2 reverse merge completed successfully
3. Priority 3 plugins integrated in 3-4 batches
4. All imports validated
5. ~370KB of new functionality integrated
6. Zero breaking changes to main codebase
7. All commits have clear changelogs
8. Ready to move to Phase 3 (Medium-value plugins)

---

## Phase 3 Preview (Future)

After Phase 2, Phase 3 will focus on:
- **Medium-value plugins** with some dependencies or complexity
- **Integration refinements** based on Phase 2 learnings
- **Performance optimizations** from enhanced tier
- Estimated: 2-3 hours, 15-20 plugins

---

## Command Reference

### Backup Before Phase 2
```bash
mkdir -p plugins/_backup_phase2
cp -r plugins/game_automation plugins/_backup_phase2/game_automation_backup
cp -r plugins/local_agent_host plugins/_backup_phase2/local_agent_host_backup
```

### Copy from Sandboxes
```bash
# game_automation
cp -r /c/Users/aarog/.local/share/opencode/worktree/a962f36b10b5f1d2fa29d3fdcd30167e59daea91/eager-knight/plugins/game_automation/* plugins/game_automation/

# local_agent_host additions from curious-moon
cp /c/Users/aarog/.local/share/opencode/worktree/a962f36b10b5f1d2fa29d3fdcd30167e59daea91/curious-moon/plugins/local_agent_host/agent_executor.py plugins/local_agent_host/
cp /c/Users/aarog/.local/share/opencode/worktree/a962f36b10b5f1d2fa29d3fdcd30167e59daea91/curious-moon/plugins/local_agent_host/guild_integration.py plugins/local_agent_host/
```

### Test Imports
```bash
python -c "from plugins.game_automation import *; print('game_automation OK')"
python -c "from plugins.local_agent_host import *; print('local_agent_host OK')"
```

---

## Resources

- **Analysis Document:** README_OPENCODE_ANALYSIS.md
- **Plugin Comparison:** PLUGIN_COMPARISON.csv
- **Sandbox Locations:** See SANDBOX_EXTRACTION_SUMMARY.md
- **Implementation Checklist:** IMPLEMENTATION_CHECKLIST.md

---

## Ready to Begin?

When ready, Phase 2 Session 1 will:
1. Create `_backup_phase2` directory
2. Copy game_automation from eager-knight
3. Copy missing local_agent_host files from curious-moon
4. Run comprehensive import tests
5. Create commit with complete changelog

**Estimated time for Session 1:** 45 minutes - 1.5 hours

---

*Last Updated: Phase 1 Complete (Commit 266bdf75)*  
*Next Phase: Phase 2 Session 1 - Priority 1 & 2 Integration*
