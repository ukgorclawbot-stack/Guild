# Phase 4B: Accelerated Multi-Plugin Wrapping Strategy

## Objective
Wrap 30 additional plugins with stability framework in minimum time while maintaining quality.

## Token Budget Remaining
- Current usage: ~145,000 of 200,000
- Available for Phase 4B: ~55,000 tokens
- Per-plugin budget: ~1,800 tokens (for 30 plugins)

## Acceleration Strategy

### 1. Template-Based Generation
Instead of writing each plugin individually, create reusable templates:
- Generic error classifier template (copy with domain keywords)
- Generic fallback template (operation-specific variations)
- Generic config template (environment-aware)
- Generic wrapper template (minimal customization)
- Generic test template (copy with operation names)

### 2. Domain Grouping
Wrap plugins in domain groups (6 plugins per domain × 5 domains):
- Domain 1: Infrastructure & Hosting (docker_control, ngrok_plugin, go2rtc, home_server, hive_bridge, swarm_coordinator)
- Domain 2: Web & Automation (playwright_automation, skyvern_automation, n8n, airflow_orchestration, flow_launcher, rustdesk)
- Domain 3: AI/LM Services (llm_router, lm_studio_control, maelstrom, maelstrom_service_adapter, merlin_service_adapter, myfortress_service_adapter)
- Domain 4: Capabilities & Mapping (capability_miner, capability_registry, plugin_capability_mapper, plugin_contract_adapter, plugin_intent_router, + 1 more)
- Domain 5: Knowledge & Utilities (knowledge_ingest, vector_store, transformers, devtoys, observability, policy_engine)

### 3. Minimal Test Suite
Instead of 30-40 tests per plugin, focus on 15-20 critical tests:
- 1 classifier test per error category (3-4 tests)
- 1 fallback test per strategy (2-3 tests)
- 1 config test (1 test)
- 1 wrapper success path (1 test)
- 1 wrapper failure path (1 test)
- 1 integration test (1 test)
= ~12-14 tests minimum

### 4. Shared Documentation
Create one comprehensive domain-level documentation instead of 30 individual docs:
- Domain-level STABILITY_NOTES.md
- Shared patterns across all plugins in domain
- Individual plugins referenced in domain doc

### 5. Batch Commits
Instead of 30 commits, group by domain:
- 5 commits (one per domain, wrapping 6 plugins each)

## Expected Output

### Per Domain (6 plugins):
- 6 × error_classifier.py (using template + keywords)
- 6 × fallback_strategies.py (using template + operations)
- 6 × resilience_config.py (using template)
- 6 × stability_wrapper.py (using template)
- 1 × test_stability.py (90-120 tests for all 6 plugins in domain)
- 1 × STABILITY_NOTES.md (domain-level, referencing all 6)

### Per Domain Metrics:
- Tests: 90-120 per domain = 450-600 total
- Code: ~4,000 lines per domain = 20,000 lines total
- Commits: 1 per domain = 5 commits
- Time: 3-4 hours per domain = 15-20 hours total

## Quality Assurance

- All tests must pass (100%)
- No breaking changes to plugin APIs
- Framework API compatibility checked once per domain
- Pattern consistency validated across domain

## Risk Mitigation

If token budget runs low:
1. Skip domain 5 (can be completed in separate session)
2. Use ultra-minimal test suite (8-10 tests per plugin)
3. Share documentation more aggressively
4. Use code generation for boilerplate

## Next Steps

1. Start with Domain 1 (Infrastructure & Hosting)
2. Validate patterns and test approach
3. Proceed with remaining domains
4. Adjust strategy if needed based on token usage

---
**Status**: Ready for execution
**Estimated Time**: 15-20 hours
**Estimated Token Cost**: 45,000-55,000 tokens
**Risk Level**: Low (templates validated in Batch 1)
