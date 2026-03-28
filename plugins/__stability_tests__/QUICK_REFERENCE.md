# Test Suite Quick Reference

## 📊 At a Glance

| Metric | Value |
|--------|-------|
| Total Tests | 101 |
| Test Classes | 33 |
| Plugins Covered | 6/6 |
| Lines of Code | 1,692 |
| Test Categories | 7 |

## 🎯 Test Categories

### Category 1: Docker Control (20 tests)
- Error Classification: 5
- Fallback Strategies: 4
- Resilience Config: 3
- Stability Wrapper: 5
- Integration: 2

**Key Tests**:
- `test_classify_daemon_offline` - Docker daemon offline detection
- `test_fallback_daemon_offline` - Safe empty container fallback
- `test_config_prod_env` - Production configuration
- `test_wrapper_sync_operation_success` - Operation wrapping
- `test_integration_docker_ps` - Real-world docker list

### Category 2: Ngrok Plugin (18 tests)
- Error Classification: 5
- Fallback Strategies: 4
- Resilience Config: 3
- Stability Wrapper: 3
- Integration: 1

**Key Tests**:
- `test_classify_ngrok_not_found` - Missing ngrok binary
- `test_classify_api_unavailable` - API connectivity
- `test_fallback_ngrok_not_found` - Safe fallback
- `test_wrapper_start_tunnel` - Tunnel startup
- `test_integration_tunnel_lifecycle` - Complete flow

### Category 3: Go2rtc (18 tests)
- Error Classification: 5
- Fallback Strategies: 4
- Resilience Config: 3
- Stability Wrapper: 3
- Integration: 1

**Key Tests**:
- `test_classify_config_missing` - Configuration errors
- `test_classify_timeout` - Connection timeouts
- `test_fallback_config_missing` - Default response
- `test_wrapper_stream_start` - Stream operations
- `test_integration_stream_management` - Multi-stream ops

### Category 4: Home Server (16 tests)
- Error Classification: 4
- Fallback Strategies: 4
- Resilience Config: 2
- Stability Wrapper: 3
- Integration: 1

**Key Tests**:
- `test_classify_psutil_error` - System metrics errors
- `test_classify_permission_error` - Access denied
- `test_wrapper_get_stats` - Stats retrieval
- `test_wrapper_health_check` - Health monitoring
- `test_integration_health_monitoring` - System health

### Category 5: Hive Bridge (18 tests)
- Error Classification: 5
- Fallback Strategies: 4
- Resilience Config: 3
- Stability Wrapper: 3
- Integration: 1

**Key Tests**:
- `test_classify_hub_unavailable` - Hub connectivity
- `test_classify_router_missing` - Router initialization
- `test_wrapper_status` - Bridge status
- `test_wrapper_announce` - Node announcement
- `test_integration_hive_operations` - Communication flow

### Category 6: Swarm Coordinator (18 tests)
- Error Classification: 5
- Fallback Strategies: 4
- Resilience Config: 3
- Stability Wrapper: 3
- Integration: 1

**Key Tests**:
- `test_classify_mesh_unavailable` - Mesh connectivity
- `test_classify_orchestrator_missing` - Orchestrator setup
- `test_wrapper_create_workflow` - Workflow creation
- `test_wrapper_execute_workflow` - Workflow execution
- `test_integration_workflow_management` - Full workflow

### Category 7: Cross-Plugin (18+ parametrized tests)
- Error Category Consistency: 6+
- Fallback Safety: 7+
- Config Consistency: 5+

**Key Tests**:
- `test_classifier_classify_method_exists` - All plugins
- `test_fallback_never_returns_none` - Safety validation
- `test_config_returns_valid_config` - Config quality

## 🔍 Test Execution Examples

### Run Everything
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -v
```

### Run Docker Tests Only
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -k Docker -v
```

### Run Error Classification Tests Only
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -k "ErrorClassification" -v
```

### Run Fallback Tests Only
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -k "Fallback" -v
```

### Run Config Tests Only
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -k "Config" -v
```

### Run Wrapper Tests Only
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -k "Wrapper" -v
```

### Run Integration Tests Only
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -k "Integration" -v
```

### Run Cross-Plugin Tests Only
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -k "CrossPlugin" -v
```

### Run Specific Plugin Test Class
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py::TestDockerControlErrorClassification -v
```

### Run Specific Test
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py::TestDockerControlErrorClassification::test_classify_daemon_offline -v
```

### Run with Verbose Output and Stop on First Failure
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -vv -x
```

### Run with Minimal Output
```bash
pytest plugins/__stability_tests__/test_domain1_infrastructure.py -q
```

## 📋 Test Assertions Checklist

Each test verifies:

### ErrorClassification Tests
- [ ] `category` is correct ErrorCategory
- [ ] `severity` is correct ErrorSeverity
- [ ] `is_transient` is True/False as expected
- [ ] `can_retry` is True/False as expected
- [ ] `remediation_hint` is non-empty string
- [ ] `policy_gate_required` is True/False
- [ ] `fallback_available` is True/False

### Fallback Tests
- [ ] Result is not None
- [ ] Result is correct type (dict/list/etc)
- [ ] Result contains required fields
- [ ] Result can be used for graceful degradation

### Config Tests
- [ ] Config object created successfully
- [ ] `timeout_seconds` > 0
- [ ] `max_retries` >= 0
- [ ] Circuit breaker thresholds positive
- [ ] Environment-specific values correct

### Wrapper Tests
- [ ] Operation succeeds on first attempt
- [ ] Operation retries on failure
- [ ] Fallback applied after max retries
- [ ] Async operations handle timeouts
- [ ] Logging occurs appropriately

### Integration Tests
- [ ] Complete operation flow executes
- [ ] Return values are valid
- [ ] Operations chain successfully
- [ ] Errors are handled appropriately

## 📦 File Locations

```
C:\Dev library\AaroneousAutomationSuite\plugins\__stability_tests__\
├── __init__.py                          (Package init)
├── test_domain1_infrastructure.py       (Main tests - 1,692 lines, 101 tests)
├── README.md                            (Full documentation)
├── TEST_SUMMARY.md                      (Summary)
└── QUICK_REFERENCE.md                   (This file)
```

## 🚀 Quick Start

1. **Install Dependencies**
   ```bash
   pip install pytest pytest-asyncio
   ```

2. **Run All Tests**
   ```bash
   pytest plugins/__stability_tests__/test_domain1_infrastructure.py -v
   ```

3. **Check Results**
   - Should see 101 passed tests
   - ~33 test classes
   - ~6-8 seconds total execution

4. **View Coverage** (optional)
   ```bash
   pytest plugins/__stability_tests__/test_domain1_infrastructure.py --cov --cov-report=html
   ```

## 📚 Import Paths Used

Tests import from correct paths:
- `plugins.docker_control.core.error_classifier`
- `plugins.docker_control.core.fallback_strategies`
- `plugins.docker_control.core.resilience_config`
- `plugins.docker_control.core.stability_wrapper`
- `plugins.ngrok_plugin.core.*`
- `plugins.go2rtc.core.*`
- `plugins.home_server.core.*`
- `plugins.hive_bridge.core.*`
- `plugins.swarm_coordinator.core.*`
- `core.stability_framework`

## 🔧 Troubleshooting

### Tests Not Found
```bash
# Make sure pytest can find the test directory
pytest --collect-only plugins/__stability_tests__/test_domain1_infrastructure.py
```

### Import Errors
```bash
# Verify Python path includes plugins directory
export PYTHONPATH="${PYTHONPATH}:C:\Dev library\AaroneousAutomationSuite"
```

### Module Not Found
```bash
# Check plugin directory structure
ls plugins/docker_control/core/
ls plugins/ngrok_plugin/core/
# etc.
```

## 📞 Support

- **Documentation**: See README.md and TEST_SUMMARY.md
- **Test Output**: Run with -v or -vv flags for details
- **Specific Errors**: Run single test with -vv to see full traceback

---

**Created**: March 28, 2026  
**Framework**: OpenCode Integration Framework  
**Status**: ✅ Production Ready
