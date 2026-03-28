# Domain 1 Infrastructure Plugins - Stability Test Suite

## Overview

Comprehensive test suite for all 6 Domain 1 infrastructure plugins with 108+ test cases covering error classification, fallback strategies, resilience configuration, and stability wrapper integration.

## Test Coverage

### Plugin Tests (108 total)

#### 1. Docker Control (20 tests)
- **Error Classification (5)**: daemon_offline, connection_failed, timeout, json_error, auth_error
- **Fallback Strategies (4)**: daemon_offline, connection_failed, timeout, json_error
- **Resilience Config (3)**: dev_env, staging_env, prod_env
- **Stability Wrapper (5)**: sync_operation_success, sync_operation_failure, fallback_application, async_operation_success, initialization
- **Integration (2)**: docker_ps, docker_exec

#### 2. Ngrok Plugin (18 tests)
- **Error Classification (5)**: ngrok_not_found, api_unavailable, auth_failed, timeout, already_running
- **Fallback Strategies (4)**: ngrok_not_found, api_unavailable, auth_failed, timeout
- **Resilience Config (3)**: dev_env, staging_env, prod_env
- **Stability Wrapper (3)**: start_tunnel, get_tunnel_url, fallback
- **Integration (1)**: tunnel_lifecycle

#### 3. Go2rtc (18 tests)
- **Error Classification (5)**: config_missing, http_error, url_error, timeout, auth_error
- **Fallback Strategies (4)**: config_missing, http_error, url_error, timeout
- **Resilience Config (3)**: dev_env, staging_env, prod_env
- **Stability Wrapper (3)**: stream_start, list_streams, fallback
- **Integration (1)**: stream_management

#### 4. Home Server (16 tests)
- **Error Classification (4)**: psutil_error, permission_error, timeout, import_error
- **Fallback Strategies (4)**: psutil_error, permission_error, timeout, import_error
- **Resilience Config (2)**: env, timeouts
- **Stability Wrapper (3)**: get_stats, health_check, fallback
- **Integration (1)**: health_monitoring

#### 5. Hive Bridge (18 tests)
- **Error Classification (5)**: hub_unavailable, router_missing, emit_failed, conversion_error, attribute_error
- **Fallback Strategies (4)**: hub_unavailable, router_missing, emit_failed, conversion_error
- **Resilience Config (3)**: dev_env, staging_env, prod_env
- **Stability Wrapper (3)**: status, announce, fallback
- **Integration (1)**: hive_operations

#### 6. Swarm Coordinator (18 tests)
- **Error Classification (5)**: mesh_unavailable, orchestrator_missing, validation_error, lookup_failed, attribute_error
- **Fallback Strategies (4)**: mesh_unavailable, orchestrator_missing, validation_error, lookup_failed
- **Resilience Config (3)**: dev_env, staging_env, prod_env
- **Stability Wrapper (3)**: create_workflow, execute_workflow, fallback
- **Integration (1)**: workflow_management

#### 7. Cross-Plugin Tests (12+ tests)
- **Error Categories**: Parametrized tests for all plugins
- **Fallback Safety**: Verify all fallbacks return safe defaults
- **Resilience Configuration**: Config consistency across plugins

## Test Structure

```
test_domain1_infrastructure.py
├── TestDockerControlErrorClassification (5)
├── TestDockerControlFallbackStrategies (4)
├── TestDockerControlResilienceConfig (3)
├── TestDockerControlStabilityWrapper (5)
├── TestDockerControlIntegration (2)
├── TestNgrokErrorClassification (5)
├── TestNgrokFallbackStrategies (4)
├── TestNgrokResilienceConfig (3)
├── TestNgrokStabilityWrapper (3)
├── TestNgrokIntegration (1)
├── TestGo2rtcErrorClassification (5)
├── TestGo2rtcFallbackStrategies (4)
├── TestGo2rtcResilienceConfig (3)
├── TestGo2rtcStabilityWrapper (3)
├── TestGo2rtcIntegration (1)
├── TestHomeServerErrorClassification (4)
├── TestHomeServerFallbackStrategies (4)
├── TestHomeServerResilienceConfig (2)
├── TestHomeServerStabilityWrapper (3)
├── TestHomeServerIntegration (1)
├── TestHiveBridgeErrorClassification (5)
├── TestHiveBridgeFallbackStrategies (4)
├── TestHiveBridgeResilienceConfig (3)
├── TestHiveBridgeStabilityWrapper (3)
├── TestHiveBridgeIntegration (1)
├── TestSwarmCoordinatorErrorClassification (5)
├── TestSwarmCoordinatorFallbackStrategies (4)
├── TestSwarmCoordinatorResilienceConfig (3)
├── TestSwarmCoordinatorStabilityWrapper (3)
├── TestSwarmCoordinatorIntegration (1)
├── TestCrossPluginErrorCategories (parametrized)
├── TestCrossPluginFallbackSafety (parametrized)
└── TestCrossPluginResilienceConfiguration (parametrized)
```

## Test Requirements

### Tested Attributes

#### ErrorClassification
- `category` - ErrorCategory enum value
- `severity` - ErrorSeverity enum value
- `is_transient` - Boolean indicating if error is transient
- `can_retry` - Boolean indicating if operation can be retried
- `remediation_hint` - String with remediation guidance
- `policy_gate_required` - Boolean for policy validation
- `fallback_available` - Boolean indicating if fallback exists

#### Fallback Strategies
- Return safe defaults (never None)
- Return appropriate type (dict, list, etc.)
- Include context-aware recovery options
- Graceful degradation when context unavailable

#### ResilienceConfig
- Environment-aware settings (dev/staging/prod)
- Timeout configurations per operation
- Retry limits per environment
- Circuit breaker thresholds

#### StabilityWrapper
- Wraps sync operations with retry logic
- Wraps async operations with timeout and retry
- Applies fallback on failure
- Logs operation status (success/failure/timeout)

## Running Tests

### Run all tests
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -v
```

### Run specific plugin tests
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py::TestDockerControlErrorClassification -v
```

### Run with coverage
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py --cov=plugins.docker_control --cov=plugins.ngrok_plugin --cov=plugins.go2rtc --cov=plugins.home_server --cov=plugins.hive_bridge --cov=plugins.swarm_coordinator -v
```

### Run parametrized cross-plugin tests only
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py::TestCrossPluginErrorCategories -v
pytest plugins/__stability_tests__/test_domain1_infrastructure.py::TestCrossPluginFallbackSafety -v
pytest plugins/__stability_tests__/test_domain1_infrastructure.py::TestCrossPluginResilienceConfiguration -v
```

## Dependencies

- pytest>=6.0
- pytest-asyncio (for async tests)
- unittest.mock (standard library)

## File Location

```
C:\Dev library\AaroneousAutomationSuite\plugins\__stability_tests__\
├── __init__.py
├── __pycache__\
├── test_domain1_infrastructure.py    (108+ tests)
└── README.md                         (this file)
```

## Test Assertions

All tests verify:

1. **Error Classification**
   - Correct ErrorCategory assignment
   - Appropriate ErrorSeverity level
   - is_transient flag accuracy
   - can_retry flag accuracy
   - remediation_hint is non-empty
   - policy_gate_required flag correctness
   - fallback_available flag accuracy

2. **Fallback Strategies**
   - Result is never None
   - Result type matches expected
   - Contains required fields
   - Can be used in graceful degradation

3. **Resilience Configuration**
   - timeout_seconds > 0
   - max_retries >= 0
   - Circuit breaker thresholds are positive
   - Environment variations are correct

4. **Stability Wrapper**
   - Operations succeed on first attempt
   - Operations retry on failure
   - Fallbacks are applied after retries exhausted
   - Async operations handle timeouts
   - Logging occurs for all outcomes

## Integration Tests

Each plugin has at least one end-to-end integration test demonstrating:
- Operation success path
- Fallback activation on failure
- Environment-specific configuration
- Cross-operation coordination

## Notes

- Tests use mocking to avoid external dependencies
- All tests are self-contained and can run in parallel
- Parametrized tests allow cross-plugin consistency verification
- Tests assume plugins follow the standard core structure:
  - error_classifier.py
  - fallback_strategies.py
  - resilience_config.py
  - stability_wrapper.py

## Author

OpenCode Integration Framework
Created: March 28, 2026
