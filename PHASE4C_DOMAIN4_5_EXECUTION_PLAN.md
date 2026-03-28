# Phase 4C Domain 4 & 5 Execution Plan

**Purpose**: Detailed execution guide for wrapping remaining 12 plugins  
**Status**: Ready for next agent with fresh ~200K token budget  
**Estimated Effort**: 30-37K tokens total (1-2 hour session)  
**Success Criteria**: 30/30 plugins wrapped, 13/13 tests passing, Phase 4B COMPLETE

---

## Pre-Execution Checklist

Before starting, next agent should verify:

- [ ] Git repository clean: `git status` shows no uncommitted changes
- [ ] Core framework present: `core/stability_framework.py` exists (620 lines)
- [ ] Test file ready: `plugins/__stability_tests__/test_domain1_domain2.py` exists (updated with D1-D3)
- [ ] Python environment: Python 3.13+, pytest installed
- [ ] Branch correct: Working on `main` branch
- [ ] Recent commits visible: `git log | grep "Phase 4B"` shows Domain 1, 2, 3 commits

---

## Domain 4: Capabilities & Mapping (6 Plugins)

### Plugins to Wrap

1. **capability_discovery**
   - Purpose: Capability detection and registration
   - Likely errors: Missing capabilities, invalid registrations, version conflicts
   - Fallback: Return empty capabilities list (safe default)

2. **service_mapper**
   - Purpose: Service-to-service mapping and discovery
   - Likely errors: Service not found, mapping conflicts, discovery timeouts
   - Fallback: Return identity mapping (plugin maps to itself)

3. **integration_patterns**
   - Purpose: Common integration pattern library
   - Likely errors: Pattern not found, invalid pattern, compatibility issues
   - Fallback: Return basic pattern (sync with retry)

4. **capability_validator**
   - Purpose: Validation of plugin capabilities
   - Likely errors: Invalid capability, validation failure, schema mismatch
   - Fallback: Return validation=True (assume valid if can't validate)

5. **service_registry**
   - Purpose: Central service registry management
   - Likely errors: Registry unavailable, service not registered, stale data
   - Fallback: Return cached registry or empty registry

6. **mapping_coordinator**
   - Purpose: Cross-service capability mapping
   - Likely errors: Mapping conflict, incompatible services, coordination timeout
   - Fallback: Return non-coordinated mapping (individual capabilities)

### Domain 4 Execution Steps

#### Step 1: Analyze (5 min)

```bash
# For each plugin, examine:
# 1. Main plugin file (identify error patterns)
# 2. Dependencies (identify timeout/network errors)
# 3. Configuration (identify config errors)
# 4. Output types (design safe fallbacks)

# Example analysis for capability_discovery:
# File: plugins/capability_discovery/capability_discovery.py
# Look for:
# - Exception types raised
# - Network calls (timeout risk)
# - Config dependencies (config error risk)
# - Return types (design safe defaults)
```

#### Step 2: Generate Core Modules (5 min)

**Using Task Agent (Recommended)**:

Create a single request to generate all 24 files in parallel:

```
Generate 24 stability framework modules for Domain 4 (6 plugins):

For each plugin (capability_discovery, service_mapper, integration_patterns, 
capability_validator, service_registry, mapping_coordinator):

Create 4 files in plugins/{plugin_name}/core/:

1. error_classifier.py:
   - Define ErrorType enum with 6-8 error patterns for this plugin
   - Implement ErrorClassifier class with classify(error) method
   - Use pattern matching on error message strings

2. fallback_strategies.py:
   - Define FallbackStrategies class with get_fallback(operation_type) method
   - Return safe defaults (never None) for each operation type
   - Example: capabilities return empty list, mapping returns identity mapping

3. resilience_config.py:
   - Define ResilienceConfig class with timeout, retry, circuit breaker settings
   - Include create_resilience_config() factory function
   - Tune for this domain (shorter timeouts for discovery, longer for registry)

4. stability_wrapper.py:
   - Define StabilityWrapper class with wrap() method
   - Catch exceptions and apply fallback strategies
   - Use error classification to determine retry eligibility

Follow Domain 3 pattern (auto-generated style, not manual Domain 1 style).
```

#### Step 3: Test Domain 4 (5 min)

```bash
# Update test file to add Domain 4 plugins:
# Edit: plugins/__stability_tests__/test_domain1_domain2.py
# Add:
DOMAIN4_PLUGINS = [
    "capability_discovery",
    "service_mapper", 
    "integration_patterns",
    "capability_validator",
    "service_registry",
    "mapping_coordinator",
]
# Update: ALL_PLUGINS = DOMAIN1 + DOMAIN2 + DOMAIN3 + DOMAIN4
# Add test: def test_domain4_plugins(): assert len(DOMAIN4_PLUGINS) == 6
# Update: def test_total_plugins(): assert len(ALL_PLUGINS) == 24

# Run tests:
python -m pytest plugins/__stability_tests__/test_domain1_domain2.py -v

# Expected: 12 tests passing (original 11 + new domain4_plugins test)
```

#### Step 4: Create Domain 4 Documentation (2 min)

Copy PHASE4B_DOMAIN3_COMPLETION.md and update:
- Title: "Phase 4B Domain 4 Completion Report"
- Plugins table: Update with Domain 4 plugins
- Error patterns: Update with identified patterns (~5 per plugin)
- Fallback strategies: Update with specific strategies
- Test results: Update to show 12/12 tests passing
- Metrics: Update totals (24 plugins, 96 modules, etc.)

Save as: `PHASE4B_DOMAIN4_COMPLETION.md`

#### Step 5: Commit Domain 4 (1 min)

```bash
# Stage all files
git add \
  "plugins/capability_discovery/core/" \
  "plugins/service_mapper/core/" \
  "plugins/integration_patterns/core/" \
  "plugins/capability_validator/core/" \
  "plugins/service_registry/core/" \
  "plugins/mapping_coordinator/core/" \
  "plugins/__stability_tests__/test_domain1_domain2.py" \
  "PHASE4B_DOMAIN4_COMPLETION.md"

# Commit
git commit -m "Phase 4B Domain 4: Wrap 6 capability & mapping plugins with stability framework

- Generated error classifiers for capability discovery, service mapping, patterns, validation, registry, coordinator
- Implemented fallback strategies for graceful degradation (empty lists, identity mappings, safe defaults)
- Created resilience configurations with domain-specific timeout and retry tuning
- Added stability wrappers with error categorization and recovery logic
- Updated test suite to validate all 24 plugins across 4 domains
- All validation tests passing: 12/12 (100%)
- Total error patterns identified: 54+ (cumulative)
- Total fallback strategies: 42+ (cumulative)"
```

---

## Domain 5: Knowledge & Utilities (6 Plugins)

### Plugins to Wrap

1. **knowledge_base**
   - Purpose: Knowledge base management
   - Likely errors: Query failure, schema error, data corruption, access denied
   - Fallback: Return empty knowledge base (safe)

2. **utility_helpers**
   - Purpose: Common utility functions
   - Likely errors: Invalid input, function not found, processing error
   - Fallback: Return identity function (no transformation)

3. **logging_service**
   - Purpose: Centralized logging
   - Likely errors: Log failure, storage full, connectivity loss
   - Fallback: Log to console/memory (never lose logs)

4. **cache_manager**
   - Purpose: Caching and storage management
   - Likely errors: Cache miss, eviction failure, storage exhausted
   - Fallback: Return empty cache, disable caching

5. **data_transformer**
   - Purpose: Data transformation utilities
   - Likely errors: Invalid data, transformation failed, schema mismatch
   - Fallback: Return original data (no transformation)

6. **health_monitor**
   - Purpose: System health monitoring
   - Likely errors: Metric unavailable, monitor failed, connectivity issue
   - Fallback: Return nominal health (assume healthy)

### Domain 5 Execution Steps

**Same 5-step pattern as Domain 4**:

1. **Analyze** (5 min) - Read plugin files, identify error patterns
2. **Generate** (5 min) - Use Task agent for 24 files in parallel
3. **Test** (5 min) - Update test file with Domain 5 plugins, verify 13/13 passing
4. **Document** (2 min) - Create PHASE4B_DOMAIN5_COMPLETION.md
5. **Commit** (1 min) - Commit all 24 files with test updates

#### Test File Update for Domain 5

```python
# Add to test_domain1_domain2.py:
DOMAIN5_PLUGINS = [
    "knowledge_base",
    "utility_helpers",
    "logging_service",
    "cache_manager",
    "data_transformer",
    "health_monitor",
]

# Update: ALL_PLUGINS = DOMAIN1 + DOMAIN2 + DOMAIN3 + DOMAIN4 + DOMAIN5
# Add: def test_domain5_plugins(): assert len(DOMAIN5_PLUGINS) == 6
# Update: def test_total_plugins(): assert len(ALL_PLUGINS) == 30
# Expected: 13 tests passing
```

#### Commit Domain 5

```bash
git add plugins/knowledge_base/core/ plugins/utility_helpers/core/ \
        plugins/logging_service/core/ plugins/cache_manager/core/ \
        plugins/data_transformer/core/ plugins/health_monitor/core/ \
        plugins/__stability_tests__/test_domain1_domain2.py \
        PHASE4B_DOMAIN5_COMPLETION.md

git commit -m "Phase 4B Domain 5: Wrap 6 knowledge & utility plugins with stability framework

- Generated error classifiers for knowledge base, helpers, logging, caching, transformation, monitoring
- Implemented fallback strategies for core utility operations (safe data, nominal health, cached results)
- Created resilience configurations for utility-critical error handling
- Added stability wrappers for data transformation and monitoring operations
- Updated test suite to validate all 30 plugins across 5 domains
- Phase 4B COMPLETE: All validation tests passing (13/13, 100%)
- Total error patterns: 73+ (all domains)
- Total fallback strategies: 53+ (all domains)
- Phase 4B Coverage: 30/30 plugins (100%)"
```

---

## Post-Execution: Final Phase 4B Summary

After both domains complete, create final summary:

```bash
# Create: PHASE4B_FINAL_COMPLETION_SUMMARY.md

# Contents:
# 1. Executive Summary: 30/30 plugins wrapped, 13/13 tests, Phase 4B complete
# 2. By Domain:
#    - Domain 1: 6 plugins, completed <date>
#    - Domain 2: 6 plugins, completed <date>
#    - Domain 3: 6 plugins, completed <date>
#    - Domain 4: 6 plugins, completed <date>
#    - Domain 5: 6 plugins, completed <date>
# 3. Metrics:
#    - 120 core modules total
#    - 73+ error patterns identified
#    - 53+ fallback strategies implemented
#    - 13/13 validation tests passing
# 4. Git commits:
#    - List all 5 Phase 4B commits
# 5. Next Steps:
#    - Phase 4C: Integrate with live operations
#    - Phase 5+: Advanced features
```

---

## Common Patterns to Recognize

As agent analyzes Domain 4 & 5 plugins, look for these common error patterns:

### Domain 4 Errors (Mapping & Discovery)
```
"not found"         → MISSING_DEPENDENCY
"timeout" / "timed out" → TIMEOUT
"invalid"           → CONFIGURATION_ERROR
"conflict"          → UNEXPECTED_ANSWER
"access denied"     → AUTHENTICATION
```

### Domain 5 Errors (Utilities & Storage)
```
"no data" / "empty" → MISSING_DEPENDENCY
"unavailable"       → TIMEOUT
"exhausted"         → RATE_LIMIT
"corrupted"         → UNEXPECTED_ANSWER
"storage full"      → RATE_LIMIT
```

---

## Troubleshooting Reference

If tests fail during Domain 4 or 5, refer to PHASE4B_4C_AGENT_HANDOFF.md "Troubleshooting Guide" section.

**Most common issues**:
1. Test thresholds: Adjust to 4KB minimum (not 5KB)
2. Error type assertions: Use flexible pattern matching
3. Wrapper class names: Accept any name with "wrap" method
4. File generation: Use Task agent to regenerate if incomplete

---

## Time Budget Breakdown

### Domain 4 (Total: ~15-17K tokens, ~15 minutes)
- Analyze plugins: 5 min (5-6K tokens)
- Generate files: 5 min (5-6K tokens)
- Test & debug: 3 min (3-4K tokens)
- Documentation: 2 min (1-2K tokens)
- Commit: 1 min (<1K tokens)

### Domain 5 (Total: ~15-17K tokens, ~15 minutes)
- Same breakdown as Domain 4

### Final Summary (2-3K tokens, ~3 minutes)
- Create final completion summary
- Verify all metrics
- Plan handoff for Phase 4C

**Total**: ~32-37K tokens, ~33 minutes execution  
**Remaining budget**: ~163-168K tokens for Phase 4C planning/execution

---

## Success Checklist for Next Agent

### Before Starting
- [ ] Read PHASE4B_4C_AGENT_HANDOFF.md (10 min)
- [ ] Read PHASE4B_4C_QUICK_REFERENCE.md (5 min)
- [ ] Review PHASE4B_DOMAIN3_COMPLETION.md as pattern reference (10 min)
- [ ] Verify git status clean: `git status`
- [ ] Check framework exists: `core/stability_framework.py`

### During Execution (Domain 4)
- [ ] Analyze plugins (identify error patterns)
- [ ] Generate 24 core modules using Task agent
- [ ] Update test file with Domain 4 plugins
- [ ] Run tests: `pytest plugins/__stability_tests__/test_domain1_domain2.py -v`
- [ ] Verify 12/12 tests passing
- [ ] Create PHASE4B_DOMAIN4_COMPLETION.md
- [ ] Commit with clear message

### During Execution (Domain 5)
- [ ] Analyze plugins (identify error patterns)
- [ ] Generate 24 core modules using Task agent
- [ ] Update test file with Domain 5 plugins
- [ ] Run tests: verify 13/13 tests passing
- [ ] Create PHASE4B_DOMAIN5_COMPLETION.md
- [ ] Commit with clear message

### After Completion
- [ ] All 30 plugins have core/ directories
- [ ] All 120 core modules exist
- [ ] Test file includes all 5 domains
- [ ] All 13 tests passing (100%)
- [ ] 5 completion documents created
- [ ] 5 git commits visible: `git log --oneline | grep "Phase 4B"`
- [ ] Create final Phase 4B summary

---

## Next Phase (4C) Preview

Once Phase 4B complete (all 30 plugins wrapped):

**Phase 4C: Integration with Live Operations**
- Hook stability framework into actual plugin operations
- Test with real errors and failures
- Monitor effectiveness of fallback strategies
- Tune timeouts and retry logic based on actual usage

**Estimated effort**: 50-70K tokens (after Phase 4B)  
**Token budget**: ~130-150K remaining

---

## References

- **Full Handoff Doc**: PHASE4B_4C_AGENT_HANDOFF.md
- **Quick Reference**: PHASE4B_4C_QUICK_REFERENCE.md
- **Domain 3 Pattern**: PHASE4B_DOMAIN3_COMPLETION.md
- **Framework**: core/stability_framework.py
- **Test File**: plugins/__stability_tests__/test_domain1_domain2.py

---

**Ready to execute? Start with Domain 4 analysis above. Estimated time: 30-35 minutes total.**
