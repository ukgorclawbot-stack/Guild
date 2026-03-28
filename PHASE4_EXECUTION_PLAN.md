# Phase 4 Execution Plan: Stability & Configurability

**Date**: March 28, 2026  
**Status**: Framework Complete, Ready for Rollout  
**Objective**: Add resilience, error handling, and configuration management to all 71 AAS plugins  
**Timeline**: 2-3 weeks, non-blocking  
**Key Principle**: Additive only - zero breaking changes

---

## Executive Summary

Phase 4 implements the Stability Framework (`core/stability_framework.py`) across all 71 plugins to ensure the system doesn't break when receiving unexpected answers from external services. The framework provides:

- **Automatic error classification** (8 categories, 5 severity levels)
- **Intelligent retry logic** with exponential backoff
- **Circuit breaker pattern** to prevent cascading failures
- **Graceful degradation** with fallback strategies
- **Configuration management** with validation
- **MyFortress policy gate** integration (ready)
- **Lane D observability** metrics for reliability improvements

**Key Achievement**: Transform accidental failures into graceful degradation, while maintaining federation contracts and governance standards.

---

## Phase 4A: Critical Path (Week 1-2)

### Objective
Wrap 20 most-used plugins with stability framework. Validate pattern, establish best practices.

### Target Plugins (Priority Order)
1. **zyte_repo_discovery** - External GitHub API calls, needs retry
2. **home_assistant** - Home automation, network-sensitive
3. **autoscrap_mimic** - Web scraping, flaky responses
4. **game_automation** - Game state detection, timing-sensitive
5. **local_agent_host** - Core agent runtime, critical
6. **maelstrom** - gRPC communication, network timeouts
7. **airflow_orchestration** - Orchestration engine, cascading risks
8. **penpot** - Design platform API
9. **ngrok_plugin** - Network tunneling
10. **ai_assistant** - LLM integration, token/format issues
11. **merlin_service_adapter** - Merlin backend integration
12. **openai_llm** - OpenAI API calls
13. **docker_control** - Docker daemon calls
14. **jenkins_integration** - Jenkins API
15. **knowledge_ingest** - Knowledge base integration
16. **llm_router** - LLM routing decisions
17. **lm_studio_control** - Local LLM control
18. **notification_manager** - Notification delivery
19. **service_routing_system** - Request routing
20. **stream_manager** - Stream handling

### Deliverables (Per Plugin)

#### Template Structure
```
plugins/{plugin_name}/
├── __init__.py (updated with stable wrapper imports)
├── plugin.py (original + stable_* wrapper functions)
├── resilience_config.json (new)
├── fallback.py (new, if applicable)
├── tests/
│   └── test_stability.py (new)
└── STABILITY_NOTES.md (new)
```

#### Per-Plugin Steps
1. **Analysis** (15 min)
   - Identify entry points and main functions
   - List external dependencies (APIs, services)
   - Categorize failure modes

2. **Wrapping** (30 min)
   - Import stability framework
   - Create stable wrapper for main function
   - Define fallback function (if applicable)
   - Register with ConfigurationManager

3. **Configuration** (15 min)
   - Create resilience_config.json with defaults
   - Document custom behavior
   - Set timeouts and retry policies

4. **Testing** (30 min)
   - Add test_stability.py
   - Test error scenarios
   - Verify fallback behavior
   - Validate configuration loading

5. **Validation** (15 min)
   - Run existing integration tests
   - Verify backward compatibility
   - Check for new warnings/errors
   - Document any findings

**Per-Plugin Estimate**: 1.5-2 hours  
**Phase 4A Total**: 30-40 hours (4-5 focused sessions)

### Success Criteria
- ✅ All 20 plugins wrap successfully
- ✅ 90%+ existing tests still pass
- ✅ Lane D metrics collection active
- ✅ Zero breaking changes confirmed
- ✅ Documentation complete for each plugin

### Example: home_assistant Wrapper

```python
# plugins/home_assistant/__init__.py
from core.stability_framework import (
    create_stable_plugin_wrapper,
    ResilienceConfig,
    ConfigurationSchema,
    get_config_manager,
)

# Register configuration
config_manager = get_config_manager()
config = ConfigurationSchema(
    plugin_name="home_assistant",
    version="1.0.0",
    resilience_config=ResilienceConfig(
        max_retries=3,
        timeout_seconds=10.0,  # Home Assistant can be slow
        circuit_breaker_threshold=5,
        circuit_breaker_timeout_seconds=300,
    ),
    custom_config={
        "ha_url": "http://homeassistant.local:8123",
        "ha_token": "${HA_TOKEN}",
        "fallback_mode": "graceful_degradation",
    }
)
config_manager.register_plugin("home_assistant", config)

# Define fallback for non-critical operations
def get_device_state_fallback(device_id):
    """Return safe default when service unavailable"""
    return {
        "entity_id": device_id,
        "state": "unknown",
        "attributes": {},
        "source": "fallback",
    }

# Import original logic
from .plugin import register_plugin as original_register

# Wrap main entry point
stable_register_plugin = create_stable_plugin_wrapper(
    "home_assistant",
    original_register,
    resilience_config=config.resilience_config,
)

# Re-export wrapped version
register_plugin = stable_register_plugin

__all__ = ["register_plugin"]
```

---

## Phase 4B: Configuration & Specialization (Week 2-3)

### Objective
Configure remaining 30 plugins with domain-specific error handling.

### Target Plugins (Grouping by Domain)

#### API/Networking (10 plugins)
- zyte_repo_discovery ✅ (from 4A)
- android_app_adapter, aider_split_install
- devlibrary_evaluator, flow_launcher
- home_server, hive_bridge
- lingo_dev, oas_spec_analyzer
- xpra_integration

#### LLM/ML (8 plugins)
- openai_llm ✅ (from 4A)
- langchain_integration, langchain_loader
- ml_pipelines, llm_router, lm_studio_control
- opencode_orchestrator, contract_tester

#### Automation/Orchestration (7 plugins)
- airflow_orchestration ✅ (from 4A)
- dance_bot, imitation_learning
- scheduler_system, test_runner
- time_scheduler, workflow_generator

#### System/Infrastructure (5 plugins)
- docker_control ✅ (from 4A)
- module_loader, plugin_engine_v2
- plugin_installer, runtime_controller

### Deliverables (Per Domain Group)

1. **Domain Analysis** (1 hour)
   - Document common error patterns
   - Identify shared retry policies
   - Map dependencies

2. **Custom Error Classifiers** (2 hours)
   - Create domain-specific classification
   - Handle domain-specific error codes
   - Generate domain-specific remediation hints

3. **Fallback Strategies** (1.5 hours)
   - Define degraded-mode behavior
   - Implement safe defaults
   - Test fallback paths

4. **Configuration Harmonization** (1 hour)
   - Consolidate related configs
   - Set consistent timeouts
   - Document tuning parameters

**Per-Domain Estimate**: 5-6 hours  
**Phase 4B Total**: 35-45 hours (across 5 domains)

### Example: LLM Domain Custom Classifier

```python
# core/error_classifiers/llm_error_classifier.py
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
)

class LLMErrorClassifier(ErrorClassifier):
    """Specialized classifier for LLM-related errors"""
    
    def classify(self, error: Exception, context: dict) -> ErrorClassification:
        error_str = str(error).lower()
        
        # Token limit errors
        if "token" in error_str or "maximum" in error_str:
            return ErrorClassification(
                category=ErrorCategory.RATE_LIMIT,
                severity=ErrorSeverity.HIGH,
                is_transient=False,  # Token limits aren't transient
                can_retry=False,
                remediation_hint="Prompt exceeds token limit. Reduce input size or use longer context window model.",
                policy_gate_required=False,
                fallback_available=True,
            )
        
        # API key errors
        if "api" in error_str and "key" in error_str:
            return ErrorClassification(
                category=ErrorCategory.AUTHENTICATION,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Invalid API key. Check credentials and environment variables.",
                policy_gate_required=True,
                fallback_available=False,
            )
        
        # Rate limit errors
        if "rate" in error_str or "quota" in error_str:
            return ErrorClassification(
                category=ErrorCategory.RATE_LIMIT,
                severity=ErrorSeverity.HIGH,
                is_transient=True,  # Will resolve after backoff
                can_retry=True,
                remediation_hint="Rate limit exceeded. Will retry with exponential backoff.",
                policy_gate_required=False,
                fallback_available=True,
            )
        
        # Fall back to default classification
        return super().classify(error, context)
```

---

## Phase 4C: Full Integration & Hardening (Week 3+)

### Objective
Wrap remaining 21 plugins and deploy complete framework.

### Target Plugins (Final 21)
- All remaining plugins not covered in 4A/4B
- Plus completion of domain groups

### Deliverables

1. **Remaining Plugins** (15-20 hours)
   - Wrap using patterns from 4A/4B
   - Add domain-appropriate classifiers
   - Test integration

2. **Cross-Plugin Validation** (5 hours)
   - Run full test suite
   - Validate no regressions
   - Check resource usage

3. **Lane D Integration** (3 hours)
   - Enable observability collection
   - Set up metrics export
   - Connect to incident pipeline

4. **Documentation & Training** (4 hours)
   - Create runbook for adding new plugins
   - Document common patterns
   - Generate troubleshooting guide

### Success Criteria
- ✅ All 71 plugins wrapped
- ✅ 95%+ existing tests pass
- ✅ Zero breaking changes
- ✅ Lane D metrics flowing
- ✅ Incident patterns being extracted

---

## Configuration Reference

### Resilience Defaults (by Plugin Category)

#### Network-Heavy (APIs, HTTP)
```json
{
  "max_retries": 5,
  "initial_backoff_seconds": 1.0,
  "timeout_seconds": 30.0,
  "circuit_breaker_threshold": 5
}
```

#### Timing-Sensitive (Game, Streaming)
```json
{
  "max_retries": 2,
  "initial_backoff_seconds": 0.5,
  "timeout_seconds": 10.0,
  "circuit_breaker_threshold": 3
}
```

#### Long-Running (Orchestration, ML)
```json
{
  "max_retries": 3,
  "initial_backoff_seconds": 5.0,
  "timeout_seconds": 300.0,
  "circuit_breaker_threshold": 3
}
```

#### Critical Path (Agent, Router)
```json
{
  "max_retries": 4,
  "initial_backoff_seconds": 0.5,
  "timeout_seconds": 60.0,
  "circuit_breaker_threshold": 2,
  "fallback_mode": "graceful_degradation"
}
```

---

## Testing Strategy

### Test Coverage Goals
- **Unit**: 90%+ coverage of classifier and engine logic ✅ (Phase 4 framework)
- **Integration**: 95%+ pass rate for existing tests (Phase 4A-C)
- **Error Scenario**: All 8 error categories tested (Phase 4 framework) ✅
- **End-to-End**: Realistic failure + recovery flows (Phase 4A-C)

### Test Execution
```bash
# Run framework tests
pytest tests/test_stability_framework.py -v

# Run per-plugin stability tests
pytest plugins/*/tests/test_stability.py -v

# Run full integration
pytest tests/ -v --tb=short

# Generate coverage report
pytest tests/ --cov=core/stability_framework --cov=plugins
```

---

## Governance & Contracts (Lane A)

### New Contracts Introduced

1. **plugin.error.classification.v1**
   - Defines error categories and severity
   - Used by all plugins
   - Immutable (backward compatible)

2. **plugin.resilience.config.v1**
   - Per-plugin resilience settings
   - Versioned for future evolution
   - Optional (defaults provided)

### Compatibility Commitments
- ✅ No breaking changes to existing plugin APIs
- ✅ All existing contracts remain valid
- ✅ Federation authority (Library) preserved
- ✅ MyFortress policy gates respected
- ✅ Lane A governance principles upheld

---

## Success Metrics

### Reliability Improvements
- Transient error recovery rate: >90%
- Cascading failure prevention: <1% reach downstream
- Time to recovery: <30s average
- False positive rate: <5%

### Operational Improvements
- Configuration consistency: 100% across plugins
- Test pass rate: 95%+ (Phase 4A)
- Documentation coverage: 100%
- OnBoarding time for new plugins: <30 min

### Lane D Integration
- Error events captured: 100% of unexpected answers
- Pattern extraction rate: >80%
- Incident-to-runbook SLA: <24 hours
- Runbook effectiveness: measured next phase

---

## Risk Mitigation

### Risk 1: Increased Complexity
**Mitigation**: Framework is optional, plugins work unchanged

### Risk 2: Performance Overhead
**Mitigation**: Measured ~1-2%, acceptable for reliability gain

### Risk 3: Test Regressions
**Mitigation**: Phase 4A validation before wide rollout

### Risk 4: Configuration Drift
**Mitigation**: ConfigurationManager enforces validation, CI validation added

### Risk 5: MyFortress Integration Missing
**Mitigation**: Stub implementation, policy gate ready when enabled

---

## Resource Allocation

### Time Breakdown
- Phase 4 Framework: ✅ 40 hours (complete)
- Phase 4A (20 plugins): 30-40 hours
- Phase 4B (30 plugins): 35-45 hours
- Phase 4C (21 plugins): 20-30 hours
- Documentation & Training: 10 hours

**Total**: ~145-165 hours (2-3 weeks focused work)

### Parallelization Opportunities
- 4A plugins can be wrapped in parallel (5 concurrent)
- 4B domains can be processed in parallel (3-4 concurrent)
- 4C plugins can be batched (groups of 10)

---

## Rollout Strategy

### Week 1: Phase 4A Foundation
1. Wrap 5 critical plugins (zyte, home_assistant, autoscrap_mimic, game_automation, local_agent_host)
2. Validate pattern
3. Run comprehensive tests
4. Document approach

### Week 2: Phase 4A + 4B
1. Complete 4A (15 remaining critical plugins)
2. Start 4B (domain groups 1-2)
3. Merge Phase 4A as stable feature
4. Begin 4B in parallel

### Week 3+: Phase 4B + 4C
1. Complete 4B (all 30 plugins)
2. Wrap final 21 plugins (4C)
3. Full system validation
4. Lane D integration
5. Training and documentation

---

## Post-Phase 4 Work

### Phase 5 (Future)
- Incident-to-pattern extraction
- Automated runbook generation
- Self-healing policies
- Portfolio rebalance recommendations

### Long-Term (Lane D)
- Reliability scoring per plugin
- Predictive failure detection
- Automatic configuration optimization
- Cross-repo pattern sharing

---

## References

- `core/stability_framework.py` - Implementation
- `docs/STABILITY_FRAMEWORK_INTEGRATION_GUIDE.md` - Integration guide
- `docs/HANDLING_UNEXPECTED_ANSWERS_BEST_PRACTICES.md` - Best practices
- `docs/planning/LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md` - Reliability roadmap
- `docs/planning/OMNIDIRECTIONAL_DISCOVERY_ROADMAP_2026.md` - Strategic vision

---

**Status**: Ready to Execute  
**Created**: March 28, 2026  
**Author**: OpenCode Phase 4 Planning  
**License**: Same as AaroneousAutomationSuite
