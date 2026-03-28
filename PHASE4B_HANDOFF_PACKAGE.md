# Phase 4B Handoff Package - Complete Execution Guide

## Document Purpose
This is a complete, self-contained handoff package for Phase 4B execution. The next agent (or this agent resuming) can use this to execute Phase 4B without additional context.

## Current Status (End of Phase 4A)

### Completed ✅
- Phase 4A Batch 1: 5/5 plugins wrapped (100%)
- Core Stability Framework: Production ready
- 178 tests passing (100%)
- 5,952 lines of implementation code
- 5 git commits documenting work

### Test Results Summary
```
zyte_repo_discovery:      26/26 passing ✅
home_assistant:           43/43 passing ✅
autoscrap_mimic:          38/38 passing ✅
game_automation:          40/40 passing ✅
local_agent_host:         31/31 passing ✅
───────────────────────────────────────
TOTAL:                   178/178 passing ✅
```

### Git Commits (Batch 1)
```
6712b6bc - Phase 4A: Wrap zyte_repo_discovery plugin
65c63e1b - Phase 4A: Wrap home_assistant plugin
3ac40e0c - Phase 4A: Wrap autoscrap_mimic plugin
eb81f963 - Phase 4A: Wrap game_automation plugin
3aea88a0 - Phase 4A: Wrap local_agent_host plugin
```

---

## Phase 4B: The 30-Plugin Challenge

### Objective
Wrap 30 additional plugins with stability framework in 5 domain groups.

### Domain Composition

#### DOMAIN 1: Infrastructure & Hosting (6 plugins)
```
docker_control              - Docker container orchestration
ngrok_plugin               - Tunnel/proxy management  
go2rtc                     - RTMP/streaming server
home_server                - Local HTTP server
hive_bridge                - Distributed coordination
swarm_coordinator          - Multi-agent orchestration
```

#### DOMAIN 2: Web & Automation (6 plugins)
```
playwright_automation      - Browser automation
skyvern_automation         - Visual automation
n8n                        - Workflow orchestration
airflow_orchestration      - Data pipeline orchestration
flow_launcher              - Workflow execution
rustdesk                   - Remote desktop control
```

#### DOMAIN 3: AI/LM Services (6 plugins)
```
llm_router                 - LLM routing/balancing
lm_studio_control          - Local language model control
maelstrom                  - ML model training
maelstrom_service_adapter  - Service adapter
merlin_service_adapter     - Service adapter
myfortress_service_adapter - Service adapter
```

#### DOMAIN 4: Capabilities & Mapping (6 plugins)
```
capability_miner           - Capability detection
capability_registry        - Registry management
plugin_capability_mapper   - Capability mapping
plugin_contract_adapter    - Contract handling
plugin_intent_router       - Intent routing
plugin_runtime_bridge      - Runtime bridging (6th plugin)
```

#### DOMAIN 5: Knowledge & Utilities (6 plugins)
```
knowledge_ingest           - Data ingestion
vector_store               - Vector storage
transformers               - Model transformers
devtoys                    - Developer tools
observability              - Monitoring/observability
policy_engine              - Policy management
```

---

## Execution Strategy: Template-Based Generation

### Why This Approach Works
- Batch 1 validated the 4-file pattern (classifier, fallbacks, config, wrapper)
- Patterns are consistent across diverse plugin types
- Domain-level test suites reduce test count (90-120 per domain vs 30-40 per plugin)
- Shared documentation eliminates redundancy

### Per-Domain Workflow (3-4 hours each)

#### Step 1: Analysis (15 minutes)
```bash
# For each domain:
1. Read all 6 plugin.py files
2. Identify shared error patterns (list them)
3. Identify shared operations/capabilities
4. Note environment/config variations
5. Plan fallback strategies for domain
```

Example for Domain 1 (Infrastructure):
- Shared errors: Port conflicts, process startup, thread lifecycle
- Shared operations: start, stop, status, health check
- Shared config: Startup timeout, retry count, circuit breaker

#### Step 2: Classifier Generation (20 minutes)
```python
# For each of 6 plugins, create error_classifier.py
# Using domain-specific keywords

class [PluginName]ErrorClassifier(ErrorClassifier):
    def _is_port_error(self, error):
        # Check for port conflicts
    def _is_startup_error(self, error):
        # Check for process startup failures
    def _is_thread_error(self, error):
        # Check for thread lifecycle errors
    # ... etc
```

Keywords to customize per plugin:
- Specific error messages from plugin.py
- Domain-specific terminology
- Error patterns from code review

#### Step 3: Fallbacks Generation (15 minutes)
```python
# For each of 6 plugins, create fallback_strategies.py
# Using operation-specific recovery

FALLBACK_MAP = {
    "port_conflict": use_alternate_port,
    "startup_failed": graceful_offline,
    "process_died": restart_process,
    # ... operation-specific fallbacks
}
```

#### Step 4: Configuration (10 minutes)
```python
# For each of 6 plugins, create resilience_config.py
# Using environment-aware 3-layer pattern

def create_resilience_config(environment: Environment):
    if environment == Environment.DEV:
        return ResilienceConfig(timeout_seconds=5.0, max_retries=1, ...)
    elif environment == Environment.STAGING:
        return ResilienceConfig(timeout_seconds=10.0, max_retries=2, ...)
    else:  # PROD
        return ResilienceConfig(timeout_seconds=15.0, max_retries=3, ...)
```

#### Step 5: Wrapper (10 minutes)
```python
# For each of 6 plugins, create stability_wrapper.py
# Minimal customization from template

class [PluginName]StabilityWrapper:
    def __init__(self, environment, observability_enabled):
        self.error_classifier = [PluginName]ErrorClassifier()
        self.resilience_engine = ResilienceEngine(
            error_classifier=self.error_classifier,
            config=create_resilience_config(environment)
        )
```

#### Step 6: Tests (45 minutes)
```python
# Create ONE test_stability.py file covering all 6 plugins
# Pattern: 15-20 tests per plugin = 90-120 tests total

# For each plugin:
# - 3-4 classifier tests (error patterns)
# - 2-3 fallback tests (recovery)
# - 1 config test (environments)
# - 2-3 wrapper tests (success + failure)
# - 1 integration test

# Run: pytest plugins/[domain]/tests/test_stability.py -v
# Must achieve: 100% pass rate
```

#### Step 7: Documentation (10 minutes)
```markdown
# Create ONE DOMAIN_STABILITY_NOTES.md
# References all 6 plugins, shared patterns
# Much shorter than 6 individual docs
```

#### Step 8: Commit (5 minutes)
```bash
git add plugins/[domain]/**/core/*.py
git add plugins/[domain]/tests/test_stability.py
git add plugins/[domain]/DOMAIN_STABILITY_NOTES.md

git commit -m "Phase 4B: Wrap [Domain Name] domain (6 plugins)

- Add error classifiers for all 6 plugins
  * Shared patterns: [list key patterns]
  
- Add fallback strategies for all 6 plugins
  * Operation-specific recovery modes
  
- Add resilience configs (3-layer)
  * Environment tuning (dev/staging/prod)
  
- Add stability wrappers
  * Framework integration
  
- Add combined test suite (90-120 tests)
  * All tests passing (100%)
  
- Add domain-level documentation
  * Shared patterns and behaviors
  
Test Results: [X]/[X] passing (100%)"
```

---

## Templates to Copy From Batch 1

### 1. Error Classifier Template
**Location**: `plugins/game_automation/core/error_classifier.py`
- 8 error patterns
- 8 detection methods (`_is_*_error`)
- Standard classification logic
- Copy and customize keywords

### 2. Fallback Strategies Template
**Location**: `plugins/game_automation/core/fallback_strategies.py`
- FALLBACK_MAP dictionary
- Operation-specific functions
- Safe defaults per operation
- Copy and customize operations

### 3. Resilience Config Template
**Location**: `plugins/game_automation/core/resilience_config.py`
- Environment enum
- GameAutomationResilienceConfig dataclass
- create_resilience_config factory
- get_operation_timeout function
- Copy and customize timeouts

### 4. Stability Wrapper Template
**Location**: `plugins/game_automation/core/stability_wrapper.py`
- Wrapper class initialization
- wrap_async_oper
