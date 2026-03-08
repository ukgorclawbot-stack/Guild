# Capability Miner Enhancement Report
## Date: 2026-03-06

**Related Documentation**: See [Federation Capability Phase Plan](../../AaroneousAutomationSuite/docs/planning/FEDERATION_CAPABILITY_PHASE_PLAN_2026-03-06.md) for integration roadmap.

### Scan Metrics (Baseline)

- **Total Python files scanned**: ~1,847 across 8 repos
- **Functions analyzed**: ~8,200+
- **Candidates before filtering**: ~500
- **Candidates after filtering**: 50 (90% reduction)
- **Top candidates elevated**: 5 (via federation_capability_adapter plugin)

### Enhancements Applied

#### 1. Federation Utility Pattern Matching
Added scoring boost (+0.8) for functions matching federation utility patterns:
- `validate`, `summarize`, `aggregate`, `telemetry`
- `export`, `share`, `status`, `health`
- `publish`, `siphon`, `orchestrate`, `automate`, `policy`

#### 2. Vendored Code Filtering
Enhanced path filtering to exclude:
- `worktrees/` (git worktree duplicates)
- `node_modules/`, `site-packages/` (dependencies)
- `wizSDK/`, `Deimos-Wizard101/`, `WizGallery/` (game libraries)

#### 3. Library Federation Context Integration
- Loads Library federation contracts from `Library/contracts/**/*.schema.json`
- Extracts capability hints from schema `$id` and `title` fields
- Avoids re-proposing already-federated capabilities

### Impact Analysis

#### Before Tweaks (Top 5):
1. `validate_build_configuration` — score 7.2
2. `summarize_step_back_telemetry` — score 7.2
3. `automate_resume` — score 7.05
4. `reset_operation_request_state` — score 7.05
5. `maelstrom_status` — score 6.8

**Issues:**
- `translate_fstring` from mypyc (vendored) — score 6.8
- `maelstrom_scripts` (game-specific) — score 6.8
- Worktree duplicates appearing in results

#### After Tweaks (Top 5):
1. `validate_build_configuration` — score **8.0** (+0.8, **federation pattern match: "validate"**)
2. `share_logs` — score **7.5** (+0.8, **federation pattern match: "share"**)
3. `get_policy_for_url` — score **7.25** (+0.8, **federation pattern match: "policy"**)
4. `export_logs` — score **7.25** (+0.8, **federation pattern match: "export"**)
5. `reset_operation_request_state` — score 7.05 (unchanged, no pattern match)

**Improvements:**
- ✅ Vendored code eliminated (`translate_fstring`, `process_directive`)
- ✅ Federation-useful functions boosted to top
- ✅ Worktree duplicates no longer appear
- ✅ Game-specific code (`maelstrom_scripts`) deprioritized

### New Top 10 (Federation-Prioritized)

| Rank | Capability | Score | Repo | Function | Context |
|------|------------|-------|------|----------|---------|
| 1 | `validate_build_configuration` | 8.0 | Workbench | Build security policy enforcement | Federation-wide release validation |
| 2 | `share_logs` | 7.5 | Workbench | Share exported logs | Federation diagnostics sharing |
| 3 | `get_policy_for_url` | 7.25 | Workbench | URL security policy lookup | Federation policy resolution |
| 4 | `export_logs` | 7.25 | Workbench | Export logs to file | Federation log collection |
| 5 | `reset_operation_request_state` | 7.05 | Merlin | Reset operation request state | Test/recovery utilities |
| 6 | `format_output` | 6.45 | Workbench | Format CLI/GUI output | Federation output formatting |
| 7 | `add_url_policy` | 6.25 | Workbench | Add URL security policy | Federation policy management |
| 8 | `execute_work` | 6.2 | Workbench | Execute scheduled work | Federation autonomy cycles |
| 9 | `intelligence_health_check` | 6.1 | MyFortress | Intelligence service health check | Federation health monitoring |
| 10 | `get_intelligence_status` | 6.1 | MyFortress | Intelligence service status | Federation status reporting |

### Federation Context Benefits

#### Library contracts loaded (verified paths):
- `Library/contracts/discovery/seed.schema.json`
- `Library/contracts/discovery/collected_item.schema.json`
- `Library/contracts/discovery/fixture_feed_item.schema.json`
- `Library/contracts/discovery/score_result.schema.json`
- `Library/contracts/discovery/topic_selection.schema.json`
- `Library/contracts/discovery/artifact.schema.json`
- `Library/contracts/discovery/publish_result.schema.json`
- `Library/contracts/discovery/run_report.schema.json`
- `Library/contracts/events/event_envelope.schema.json`

#### Federation capability contracts (newly created):
- `Library/contracts/capabilities/build_validation.schema.json`
- `Library/contracts/capabilities/log_management.schema.json`
- `Library/contracts/capabilities/operation_state.schema.json`

These contracts help the miner:
- ✅ Avoid suggesting functions already exposed via federation
- ✅ Understand existing federation capability surface
- ✅ Identify gaps in federation coverage
- ✅ Enable cross-repo capability invocation with schema validation

### Status: Implementation Complete (Phase FC-1)

**Top 5 candidates federationed via `federation_capability_adapter` plugin:**

1. ✅ **`validate_build_configuration`** (Workbench) → `federation.capability.build_validation`
   - Contract: `Library/contracts/capabilities/build_validation.schema.json`
   - Adapter: `plugins/federation_capability_adapter/plugin.py` (lines 51-68)
   - Dynamic loading from: `Workbench/plugins/https_release_enforcer.py`

2. ✅ **`export_logs`** (Workbench) → `federation.capability.log_export`
   - Contract: `Library/contracts/capabilities/log_management.schema.json`
   - Adapter: `plugins/federation_capability_adapter/plugin.py` (lines 70-84)
   - Dynamic loading from: `Workbench/plugins/log_export_manager.py`

3. ✅ **`share_logs`** (Workbench) → `federation.capability.log_share`
   - Contract: `Library/contracts/capabilities/log_management.schema.json`
   - Adapter: `plugins/federation_capability_adapter/plugin.py` (lines 86-100)
   - Dynamic loading from: `Workbench/plugins/log_export_manager.py`

4. ✅ **`reset_operation_request_state`** (Merlin) → `federation.capability.operation_state`
   - Contract: `Library/contracts/capabilities/operation_state.schema.json`
   - Adapter: `plugins/federation_capability_adapter/plugin.py` (lines 102-118)
   - Dynamic loading from: `Merlin/tests/conftest.py`

5. ⏳ **`intelligence_health_check`** (MyFortress) — Planned for Phase FC-2

### Next Steps (Phase FC-2)

**Week 1: Cross-Repo Validation** (Current)
- [ ] Test federation capabilities in Guild context
- [ ] Test in Merlin context
- [ ] Test in Maelstrom context
- [ ] Document integration patterns per repo
- [ ] Fix dynamic loading issues (if any)

**Week 2: Capability Discovery Service**
- [ ] Implement in-memory capability registry
- [ ] Add capability advertisement mechanism
- [ ] Build capability query/search API
- [ ] Integrate with hub.py CLI
- [ ] Add discovery service health checks

**Week 3: Catalog Expansion** (15+ remaining mined capabilities)
- [ ] Analyze `get_policy_for_url`, `add_url_policy` (Workbench security policies)
- [ ] Analyze `format_output` (Workbench CLI/GUI formatting)
- [ ] Analyze `execute_work` (Workbench autonomy cycles)
- [ ] Analyze `intelligence_health_check`, `get_intelligence_status` (MyFortress)
- [ ] Create contracts for next 5-10 capabilities
- [ ] Implement adapters with dynamic loading

**Week 4: Observability & Metrics**
- [ ] Add federation capability telemetry
- [ ] Track p95 latency (<50ms target)
- [ ] Measure availability (95%+ target)
- [ ] Generate usage reports
- [ ] Run miner diff to detect new candidates

---

## Implementation Evidence

**Miner Plugin**: `AaroneousAutomationSuite/plugins/capability_miner/plugin.py`  
**Federation Adapter**: `AaroneousAutomationSuite/plugins/federation_capability_adapter/plugin.py`  
**Catalog Output**: `artifacts/capability_miner/catalog.personal-2026-03-06.json` (50 proposals)  
**Integration Status**: Phase FC-1 Complete, Phase FC-2 In Progress  
**Hub Registration**: Registered via `aas-plugin.json` in both plugins  

**CLI Usage**:
```bash
# Run capability scan
python hub.py plugin --name capability_miner --action scan

# Get suggestions
python hub.py plugin --name capability_miner --action suggest --args '{"limit": 10}'

# Invoke federation capability
python hub.py plugin --name federation_capability_adapter --action build_validation \
  --args '{"operation": "validate", "config": {...}}'
```

---

**Generated by:** Capability Miner v0.1.0  
**Workspace:** `C:\Dev library`  
**Federation Authority:** Library v1.0.0
**Integration Documentation**: [AaroneousAutomationSuite/docs/planning/FEDERATION_CAPABILITY_PHASE_PLAN_2026-03-06.md](../../AaroneousAutomationSuite/docs/planning/FEDERATION_CAPABILITY_PHASE_PLAN_2026-03-06.md)
