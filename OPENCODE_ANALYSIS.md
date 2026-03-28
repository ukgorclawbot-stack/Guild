# OpenCode Sandbox Analysis Report
## Comprehensive Cross-Sandbox Code Improvements

**Analysis Date:** March 28, 2026  
**Base Path:** /c/Users/aarog/.local/share/opencode/worktree/a962f36b10b5f1d2fa29d3fdcd30167e59daea91/  
**Sandboxes Analyzed:** 7 total

---

## Executive Summary

Analysis of 7 OpenCode sandboxes reveals TWO DISTINCT IMPLEMENTATION TIERS:

**Enhanced Tier (3 sandboxes):** eager-knight, glowing-falcon, lucky-squid
- 331 plugin files, comprehensive implementations
- Advanced features across 17+ plugins
- 1 SDK source file per sandbox

**Lite Tier (3 sandboxes):** curious-moon, nimble-orchid, witty-nebula
- 280-286 plugin files, simpler implementations  
- Missing several advanced modules
- No SDK source files

**Key Finding:** Enhanced tier has ~51 additional features across 17+ plugins

### Critical Improvements Identified

1. **zyte_repo_discovery** - From 2 files (5KB) to 22 files (142KB)
2. **home_assistant** - From 3 files (1KB) to 7 files (69KB)
3. **autoscrap_mimic** - From 5 files (5KB) to 8 files (46KB)
4. **game_automation** - From 41 files to 46 files (+50KB)
5. **local_agent_host** - Curious-moon has 2 EXTRA files not in eager-knight

---

## Top 20 Plugins with Implementation Variance

| Plugin | Curious-Moon | Eager-Knight | Status |
|--------|---|---|---|
| zyte_repo_discovery | 2 (5KB) | 22 (142KB) | CRITICAL |
| home_assistant | 3 (1KB) | 7 (69KB) | CRITICAL |
| autoscrap_mimic | 5 (5KB) | 8 (46KB) | HIGH |
| game_automation | 41 (201KB) | 46 (251KB) | HIGH |
| local_agent_host | 13 (321KB) | 11 (293KB) | MEDIUM |
| maelstrom | 8 (35KB) | 11 (54KB) | MEDIUM |
| penpot | 6 (7KB) | 10 (22KB) | MEDIUM |
| aas_installer_ui_refresh | 5 (26KB) | 6 (39KB) | LOW |
| airflow_orchestration | 1 (1KB) | 2 (15KB) | LOW |
| home_assistant_integration | 1 (1KB) | 2 (13KB) | LOW |

Plus 10 more with small improvements.

---

## Top 10 Recommended Integrations

### 1. zyte_repo_discovery (CRITICAL)
**Gap:** Stub only → Complete implementation  
**Files:** 22 files, 142KB  
**Source:** eager-knight, glowing-falcon, lucky-squid  
**Risk:** LOW  
**Time:** 2-3 hours

**What's New:**
- Complete GitHub scraper integration
- Zyte API client
- Discovery service with caching
- Config schema
- 12 documentation files

**Value:** Automated discovery of automation-related repos with caching.

### 2. home_assistant (CRITICAL)
**Gap:** Stub only → Complete integration  
**Files:** 7 files, 69KB  
**Source:** eager-knight, glowing-falcon, lucky-squid  
**Risk:** LOW  
**Time:** 1-2 hours

**New Files:**
- enhanced_home_assistant.py (47KB) - Main implementation
- plugin.py (18KB) - Interface
- adapter.py (2.5KB) - HA adapter
- connector.py (1.6KB) - Connection management

**Value:** Complete smart home integration (Zwave, KNX, MQTT, entities, devices, automations).

### 3. autoscrap_mimic (CRITICAL)
**Gap:** Minimal → Enhanced with Merlin  
**Files:** 8 files, 46KB  
**Source:** eager-knight, glowing-falcon, lucky-squid  
**Risk:** MEDIUM  
**Time:** 2-3 hours

**New Files:**
- enhanced_autoscrap.py (30KB) - Advanced scraping with AI
- plugin.py (3.3KB) - Plugin interface
- README.md (8.1KB) - Documentation

**Value:** Multi-model AI-powered web scraping, content classification, entity extraction.

### 4. game_automation (HIGH)
**Gap:** Basic → Enhanced  
**Files:** 46 files (5 new), 251KB  
**Source:** eager-knight, glowing-falcon, lucky-squid  
**Risk:** MEDIUM  
**Time:** 2-4 hours

**Improvement:** +5 files with enhanced game state detection, input handling, additional adapters.

### 5. local_agent_host (MEDIUM - REVERSE MERGE)
**Special:** curious-moon HAS MORE than eager-knight!
**Missing in eager-knight:** 
- step_back.py (step-back classification, hard block qualification)
- continue_loop.py (advanced loop continuation)

**Risk:** MEDIUM  
**Time:** 1-2 hours

**Recommendation:** Merge curious-moon's features into enhanced versions.

### 6. maelstrom (HIGH)
**Gap:** 8 files (35KB) → 11 files (54KB)  
**Source:** eager-knight  
**Risk:** LOW  
**Time:** 1-2 hours

### 7. home_assistant_integration (MEDIUM)
**Gap:** 1 file (1KB) → 2 files (13KB)  
**Source:** eager-knight  
**Risk:** LOW  
**Time:** 30 minutes

### 8. airflow_orchestration (MEDIUM)
**Gap:** 1 file (1KB) → 2 files (15KB)  
**Source:** eager-knight  
**Risk:** LOW  
**Time:** 30 minutes

### 9. penpot (MEDIUM)
**Gap:** 6 files (7KB) → 10 files (22KB)  
**Source:** eager-knight  
**Risk:** LOW  
**Time:** 1 hour

### 10. ngrok_plugin (LOW)
**Gap:** 5 files (2KB) → 7 files (11KB)  
**Source:** eager-knight  
**Risk:** LOW  
**Time:** 30 minutes

---

## Additional Improvements

**Small incremental improvements in:**
- aas_installer_ui_refresh (+1 file, +13KB)
- devtoys (+1 file, +3-4KB)
- dev_studio (+2 files, +5KB)
- plugin_dependency_probe (+1 file, +5KB)
- plugin_intent_router (+1 file, +5KB)
- plugin_runtime_bridge (+1 file, +3KB)
- plugin_capability_mapper (+1 file, +3KB)
- universalization (+2 files, +3KB)
- sysadmin (+1 file, +3KB)

All with LOW risk and can be batched.

---

## Unique Plugins (Not in All Sandboxes)

**Only in Lite Tier (curious-moon, nimble-orchid, witty-nebula):**
- capability_miner (2 files, 17KB) - Possibly superseded
- federation_capability_adapter (3 files, 20KB) - Possibly legacy

**Investigation needed:** Should these be removed or integrated?

---

## Implementation Roadmap

### Phase 1: Critical (5-8 hours)
1. zyte_repo_discovery - Complete new module
2. home_assistant - Complete integration
3. autoscrap_mimic - Advanced scraping

### Phase 2: High Value (4-6 hours)
4. game_automation - Check new files
5. local_agent_host - Merge special files from curious-moon
6. maelstrom - Review additions

### Phase 3: Additional (2-3 hours)
7-10. Remaining medium priority items
Plus all incremental improvements

### Phase 4: Validation (2-4 hours)
- Test all plugins
- Check dependencies
- Performance baseline

**Total:** 13-25 hours

---

## Key Files to Review

**MUST READ:**
- eager-knight/plugins/zyte_repo_discovery/IMPLEMENTATION_SUMMARY.md
- eager-knight/plugins/zyte_repo_discovery/INTEGRATION_GUIDE.md
- eager-knight/plugins/autoscrap_mimic/README.md

**SHOULD READ:**
- eager-knight/plugins/home_assistant/enhanced_home_assistant.py (47KB)
- eager-knight/plugins/game_automation/* (all new files)
- curious-moon/plugins/local_agent_host/step_back.py
- curious-moon/plugins/local_agent_host/continue_loop.py

**NICE TO READ:**
- All other plugin improvements

---

## Risk Assessment

| Category | Risk | Time | Breaking Changes |
|----------|------|------|---|
| Phase 1 (Critical) | LOW | 5-8h | None |
| Phase 2 (High) | MEDIUM | 4-6h | Unlikely |
| Phase 3 (Additional) | LOW | 2-3h | None |
| Phase 4 (Validation) | LOW | 2-4h | Possible |

---

## Summary

**Total Improvements Available:** ~51 files, ~400-500 KB additional functionality

**Priority Order:**
1. zyte_repo_discovery (highest ROI)
2. home_assistant (most complete)
3. autoscrap_mimic (feature-rich)
4. game_automation
5. local_agent_host (reverse merge from curious-moon)
6. Everything else

**Recommended Action:** Implement Phase 1 (3 critical items) first, then Phase 2-4.

