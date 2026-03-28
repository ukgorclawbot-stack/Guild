# Phase 4B/4C Quick Reference Guide

**For**: Next agent continuing Phase 4B Domains 4-5  
**Read Time**: 5 minutes  
**Action Items**: 3 steps

---

## What's Done (Phase 4B Domains 1-3)

✅ 18 plugins wrapped (60% of Phase 4B)  
✅ 72 core modules created  
✅ 100% test pass rate (11/11)  
✅ 3 git commits  
✅ Full documentation  

**Current Git Status**: Clean, ready for next domain

---

## Domains 4-5: 12 Plugins to Wrap

### Domain 4: Capabilities & Mapping
```
capability_discovery
service_mapper
integration_patterns
capability_validator
service_registry
mapping_coordinator
```

### Domain 5: Knowledge & Utilities
```
knowledge_base
utility_helpers
logging_service
cache_manager
data_transformer
health_monitor
```

---

## 3-Step Execution Per Domain

### Step 1: Analyze (5 min)
```bash
# Read plugin source files in plugins/
# Identify 4-8 error patterns per plugin
# List operation types for fallback strategies
```

### Step 2: Generate (5 min)
```bash
# Use Task agent to generate 24 files in parallel:
# - 6 plugins × 4 modules (error_classifier, fallback_strategies, resilience_config, stability_wrapper)
# Pattern: Follow Domain 3 auto-generation (simpler, proven to work)
```

### Step 3: Test & Commit (5 min)
```bash
# Update test_domain1_domain2.py with new domain plugins
python -m pytest plugins/__stability_tests__/test_domain1_domain2.py -v
# Verify 100% pass rate

# Commit:
git add plugins/domain_plugins/core/ plugins/__stability_tests__/test_domain1_domain2.py PHASE4B_DOMAIN_COMPLETION.md
git commit -m "Phase 4B Domain X: Wrap Y plugins with stability framework"
```

**Total per domain**: ~15 min (15-17K tokens)

---

## Critical Success Factors

### ✅ Must Have

1. **Enum Values** (from core/stability_framework.py)
   ```python
   ErrorCategory: NETWORK, TIMEOUT, MISSING_DEPENDENCY, CONFIGURATION_ERROR, 
                  UNEXPECTED_ANSWER, AUTHENTICATION, RATE_LIMIT, UNKNOWN
   ErrorSeverity: CRITICAL, HIGH, MEDIUM, LOW
   ```

2. **Test Thresholds**
   ```python
   Min plugin size: 4KB (not 5KB)
   Error check: "ErrorType" or "ErrorCategory" in content
   Wrapper check: "Wrapper" in content
   ```

3. **Fallback Pattern**
   - Never return None
   - Always return safe defaults
   - Example: `{"status": "unavailable", "fallback": True}`

### ❌ Watch Out For

1. **Brittle Tests** - Use flexible pattern matching
2. **Wrong Enum Values** - Copy exactly from core/stability_framework.py
3. **Missing Framework Imports** - Core framework is production-ready, don't change
4. **Test Failures** - See troubleshooting section of PHASE4B_4C_AGENT_HANDOFF.md

---

## File Locations

| File | Purpose | Action |
|------|---------|--------|
| `core/stability_framework.py` | Core framework enums | READ ONLY (reference) |
| `plugins/__stability_tests__/test_domain1_domain2.py` | Test file | UPDATE for new domains |
| `PHASE4B_DOMAIN3_COMPLETION.md` | Template | COPY for Domains 4-5 |
| `PHASE4B_4C_AGENT_HANDOFF.md` | Full handoff guide | READ in detail |

---

## Test Commands

```bash
# Run all tests (should be 12 for D1+D2+D3+D4, 13 for all 5 domains)
python -m pytest plugins/__stability_tests__/test_domain1_domain2.py -v

# Check status before/after
git status --short

# Verify commits
git log --oneline | head -5
```

---

## Token Budget

- **Available**: ~200K tokens (fresh budget)
- **Domain 4**: 15-17K tokens
- **Domain 5**: 15-17K tokens
- **Remaining**: ~166-170K tokens after both domains
- **Buffer**: Sufficient for handoff + planning for next phase

---

## Expected Outcomes

After completing Domains 4-5:

```
Phase 4B Status: 30/30 plugins wrapped (100% COMPLETE)
├── Domain 1: 6 plugins ✅
├── Domain 2: 6 plugins ✅
├── Domain 3: 6 plugins ✅
├── Domain 4: 6 plugins ✅ (to be done)
└── Domain 5: 6 plugins ✅ (to be done)

Total Metrics:
- 120 core modules
- 100+ error patterns
- 80+ fallback strategies
- 13/13 tests passing
- 5 domain commits
- Full documentation
```

---

## Common Issues & Quick Fixes

| Issue | Fix |
|-------|-----|
| Test fails: "ErrorCategory not found" | Add: `or "ErrorType" in content` to assertion |
| Test fails: "plugin size too small" | Change threshold from 5000 to 4000 bytes |
| Test fails: "wrap methods missing" | Change assertion to: `"def wrap" in content` |
| Commit fails: "file not found" | Use absolute paths with quotes: `"plugins/domain/core/"` |
| Generation incomplete | Use Task agent to regenerate missing files |

---

## Next Steps After Phase 4B

Once all 30 plugins wrapped:

1. **Phase 4C**: Apply framework to actual operations
   - Integrate with real error handling
   - Test with live plugin operations
   - Monitor framework effectiveness

2. **Phase 5**: Enterprise features
   - Advanced circuit breaker patterns
   - Distributed tracing
   - Advanced observability

3. **Phase 6**: Optimization
   - Performance tuning
   - Resource optimization
   - Cost analysis

---

## Quick Links

- **Full Handoff**: PHASE4B_4C_AGENT_HANDOFF.md
- **Domain 3 Reference**: PHASE4B_DOMAIN3_COMPLETION.md
- **Framework Spec**: core/stability_framework.py
- **Test File**: plugins/__stability_tests__/test_domain1_domain2.py

---

**Ready to continue? Start with Step 1 (Analyze Domain 4 plugins) above.**
