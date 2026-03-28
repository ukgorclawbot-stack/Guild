"""
Comprehensive tests for Stability Framework

Validates error classification, resilience patterns, and configuration management
across various failure scenarios.

Run with: pytest tests/test_stability_framework.py -v
"""

import pytest
from datetime import datetime
from core.stability_framework import (
    ErrorClassifier,
    DefaultErrorClassifier,
    ErrorCategory,
    ErrorSeverity,
    ErrorClassification,
    ResilienceConfig,
    ResilienceEngine,
    CircuitBreaker,
    ConfigurationSchema,
    ConfigurationManager,
    PolicyGate,
    ObservabilityEvent,
    ObservabilityCollector,
    create_stable_plugin_wrapper,
)


# ============================================================================
# ERROR CLASSIFICATION TESTS
# ============================================================================


class TestDefaultErrorClassifier:
    """Test error classification logic"""

    def test_classify_type_error(self):
        """TypeError should be classified as UNEXPECTED_ANSWER"""
        classifier = DefaultErrorClassifier()
        error = TypeError("'str' object is not subscriptable")

        classification = classifier.classify(
            error,
            {
                "plugin_name": "api_client",
                "function_name": "parse_response",
                "attempts": 1,
            },
        )

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.can_retry is True
        assert "schema" in classification.remediation_hint.lower()

    def test_classify_value_error(self):
        """ValueError should be UNEXPECTED_ANSWER with MEDIUM severity"""
        classifier = DefaultErrorClassifier()
        error = ValueError("invalid literal for int(): 'abc'")

        classification = classifier.classify(
            error,
            {
                "plugin_name": "parser",
                "function_name": "convert_value",
                "attempts": 1,
            },
        )

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.severity == ErrorSeverity.MEDIUM
        assert classification.can_retry is True

    def test_classify_key_error(self):
        """KeyError should be UNEXPECTED_ANSWER (missing field)"""
        classifier = DefaultErrorClassifier()
        error = KeyError("required_field")

        classification = classifier.classify(
            error,
            {
                "plugin_name": "extractor",
                "function_name": "get_field",
                "attempts": 1,
            },
        )

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.severity == ErrorSeverity.MEDIUM

    def test_classify_timeout_error(self):
        """TimeoutError should be TIMEOUT with HIGH severity"""
        classifier = DefaultErrorClassifier()
        error = TimeoutError("Operation timed out")

        classification = classifier.classify(
            error,
            {
                "plugin_name": "api_client",
                "function_name": "request",
                "attempts": 2,
            },
        )

        assert classification.category == ErrorCategory.TIMEOUT
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.is_transient is True

    def test_classify_connection_error(self):
        """ConnectionError should be NETWORK"""
        classifier = DefaultErrorClassifier()
        error = ConnectionError("Failed to establish connection")

        classification = classifier.classify(
            error,
            {
                "plugin_name": "rpc_client",
                "function_name": "call_remote",
                "attempts": 1,
            },
        )

        assert classification.category == ErrorCategory.NETWORK
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.is_transient is True

    def test_classification_evidence_tracking(self):
        """Verify evidence is captured for analysis"""
        classifier = DefaultErrorClassifier()
        error = ValueError("test error")

        classification = classifier.classify(
            error,
            {
                "plugin_name": "test_plugin",
                "function_name": "test_func",
                "attempts": 2,
            },
        )

        assert "error_type" in classification.evidence
        assert "error_message" in classification.evidence
        assert "plugin" in classification.evidence
        assert "function" in classification.evidence
        assert classification.evidence["attempts"] == 2


# ============================================================================
# RESILIENCE ENGINE TESTS
# ============================================================================


class TestResilienceEngine:
    """Test resilience and retry logic"""

    def test_successful_execution_first_attempt(self):
        """Function succeeds on first try"""

        def success_func():
            return "success"

        engine = ResilienceEngine()
        result = engine.execute_with_resilience(
            success_func,
            context={"plugin_name": "test", "function_name": "success_func"},
        )

        assert result == "success"

    def test_retry_on_transient_error(self):
        """Transient error should be retried"""
        attempt_count = 0

        def flaky_func():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 3:
                raise TimeoutError("Temporary timeout")
            return "success"

        engine = ResilienceEngine(config=ResilienceConfig(max_retries=5))
        result = engine.execute_with_resilience(
            flaky_func, context={"plugin_name": "test", "function_name": "flaky_func"}
        )

        assert result == "success"
        assert attempt_count == 3  # Failed twice, succeeded on 3rd

    def test_fallback_on_persistent_error(self):
        """Should use fallback when main function fails"""

        def unreliable():
            raise ValueError("Persistent error")

        def fallback():
            return "fallback_result"

        engine = ResilienceEngine(config=ResilienceConfig(max_retries=1))
        result = engine.execute_with_resilience(
            unreliable,
            context={
                "plugin_name": "test",
                "function_name": "unreliable",
                "has_fallback": True,
            },
            fallback_func=fallback,
        )

        assert result == "fallback_result"

    def test_max_retries_exhaustion(self):
        """Should fail after max retries exhausted"""

        def always_fails():
            raise ValueError("Always fails")

        engine = ResilienceEngine(config=ResilienceConfig(max_retries=2))

        with pytest.raises(RuntimeError, match="All.*retry attempts exhausted"):
            engine.execute_with_resilience(
                always_fails,
                context={"plugin_name": "test", "function_name": "always_fails"},
            )

    def test_circuit_breaker_integration(self):
        """Circuit breaker should prevent cascading failures"""
        call_count = 0

        def failing_func():
            nonlocal call_count
            call_count += 1
            raise ValueError("Error")

        engine = ResilienceEngine(
            config=ResilienceConfig(
                max_retries=10,
                circuit_breaker_threshold=3,
                circuit_breaker_timeout_seconds=1,
            )
        )

        # First 3 calls execute (and fail)
        # 4th call should hit open circuit
        for i in range(4):
            with pytest.raises(RuntimeError):
                engine.execute_with_resilience(
                    failing_func,
                    context={"plugin_name": "test", "function_name": "failing"},
                )

        # Circuit should be open
        assert engine.circuit_breaker.is_open


# ============================================================================
# CIRCUIT BREAKER TESTS
# ============================================================================


class TestCircuitBreaker:
    """Test circuit breaker behavior"""

    def test_circuit_breaker_opens_on_failures(self):
        """Circuit should open after threshold failures"""
        breaker = CircuitBreaker(failure_threshold=3, timeout_seconds=60)

        def failing():
            raise ValueError("Test")

        # Cause 3 failures
        for i in range(3):
            with pytest.raises(ValueError):
                breaker.call(failing)

        assert breaker.is_open
        assert breaker.failure_count == 3

    def test_circuit_breaker_fails_fast_when_open(self):
        """Should fail immediately when circuit is open"""
        breaker = CircuitBreaker(failure_threshold=1, timeout_seconds=60)

        # Open the circuit
        with pytest.raises(ValueError):
            breaker.call(lambda: (_ for _ in ()).throw(ValueError()))

        assert breaker.is_open

        # Next call should fail fast
        def success():
            return "success"

        with pytest.raises(RuntimeError, match="Circuit breaker is OPEN"):
            breaker.call(success)

    def test_circuit_breaker_resets_on_success(self):
        """Failure count should reset after success"""
        breaker = CircuitBreaker(failure_threshold=3)

        def failing():
            raise ValueError("Test")

        # Cause 2 failures
        for i in range(2):
            with pytest.raises(ValueError):
                breaker.call(failing)

        assert breaker.failure_count == 2

        # Success should reset counter
        assert breaker.call(lambda: "success") == "success"
        assert breaker.failure_count == 0


# ============================================================================
# CONFIGURATION MANAGEMENT TESTS
# ============================================================================


class TestConfigurationManager:
    """Test configuration handling"""

    def test_register_and_load_config(self):
        """Should register and retrieve plugin configuration"""
        manager = ConfigurationManager()

        config = ConfigurationSchema(
            plugin_name="test_plugin",
            version="1.0.0",
        )

        manager.register_plugin("test_plugin", config)
        loaded = manager.load_config("test_plugin")

        assert loaded.plugin_name == "test_plugin"
        assert loaded.version == "1.0.0"

    def test_load_with_overrides(self):
        """Configuration overrides should work"""
        manager = ConfigurationManager()

        base_config = ConfigurationSchema(
            plugin_name="test_plugin",
            log_level="INFO",
        )

        manager.register_plugin("test_plugin", base_config)
        loaded = manager.load_config(
            "test_plugin", override_config={"log_level": "DEBUG"}
        )

        assert loaded.log_level == "DEBUG"

    def test_validate_configuration(self):
        """Should validate configuration constraints"""
        manager = ConfigurationManager()

        # Valid config
        valid_config = ConfigurationSchema(
            plugin_name="test",
            resilience_config=ResilienceConfig(max_retries=3),
        )

        is_valid, errors = manager.validate_config(valid_config)
        assert is_valid
        assert len(errors) == 0

        # Invalid config
        invalid_config = ConfigurationSchema(
            plugin_name="test",
            resilience_config=ResilienceConfig(max_retries=-1),
        )

        is_valid, errors = manager.validate_config(invalid_config)
        assert not is_valid
        assert len(errors) > 0


# ============================================================================
# POLICY GATE TESTS
# ============================================================================


class TestPolicyGate:
    """Test policy gate integration"""

    def test_policy_check_allowed(self):
        """Should allow actions when enabled"""
        gate = PolicyGate(policy_endpoint="http://localhost:8080/policy")

        allowed, reason = gate.check_policy(
            action="read_data", resource="public_data", context={}
        )

        # Stub implementation returns True
        assert allowed

    def test_policy_disabled_allows_all(self):
        """Should allow all when policy disabled"""
        gate = PolicyGate(policy_endpoint=None)

        allowed, reason = gate.check_policy(
            action="sensitive_action", resource="restricted_resource", context={}
        )

        assert allowed
        assert reason is None


# ============================================================================
# OBSERVABILITY TESTS
# ============================================================================


class TestObservabilityCollector:
    """Test metrics collection"""

    def test_record_event(self):
        """Should record observability events"""
        collector = ObservabilityCollector(enabled=True)

        event = ObservabilityEvent(
            event_type="error_occurred",
            severity=ErrorSeverity.HIGH,
            plugin_name="test_plugin",
            function_name="test_func",
            category=ErrorCategory.UNEXPECTED_ANSWER,
        )

        collector.record_event(event)

        assert len(collector.events) == 1
        assert collector.events[0].plugin_name == "test_plugin"

    def test_export_for_lane_d(self):
        """Should export metrics in Lane D format"""
        collector = ObservabilityCollector(enabled=True)

        # Record several events
        for i in range(3):
            event = ObservabilityEvent(
                event_type="error_occurred",
                severity=ErrorSeverity.HIGH,
                plugin_name="plugin_a",
                function_name=f"func_{i}",
                category=ErrorCategory.TIMEOUT,
            )
            collector.record_event(event)

        metrics = collector.export_for_lane_d()

        assert metrics["total_events"] == 3
        assert "by_severity" in metrics
        assert "by_category" in metrics
        assert "by_plugin" in metrics
        assert metrics["by_category"]["timeout"] == 3


# ============================================================================
# INTEGRATION TESTS
# ============================================================================


class TestCreateStablePluginWrapper:
    """Test the convenient wrapper function"""

    def test_wrapper_basic_success(self):
        """Wrapper should execute function normally"""

        def my_func(x):
            return x * 2

        wrapped = create_stable_plugin_wrapper("test", my_func)
        result = wrapped(5)

        assert result == 10

    def test_wrapper_with_fallback(self):
        """Wrapper should use fallback on error"""

        def unreliable(x):
            raise ValueError("Error")

        def fallback(x):
            return -1

        wrapped = create_stable_plugin_wrapper(
            "test",
            unreliable,
            fallback_func=fallback,
        )

        result = wrapped(5)
        assert result == -1

    def test_wrapper_with_custom_config(self):
        """Wrapper should respect custom configuration"""
        call_count = 0

        def flaky(x):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise TimeoutError("Timeout")
            return x + 10

        config = ResilienceConfig(max_retries=3)
        wrapped = create_stable_plugin_wrapper(
            "test",
            flaky,
            resilience_config=config,
        )

        result = wrapped(5)
        assert result == 15
        assert call_count == 2


# ============================================================================
# END-TO-END SCENARIO TESTS
# ============================================================================


class TestEndToEndScenarios:
    """Test realistic scenarios"""

    def test_api_client_with_retries(self):
        """Simulate API client with network retries"""
        attempt = 0

        def api_call(endpoint):
            nonlocal attempt
            attempt += 1
            if attempt < 3:
                raise ConnectionError("Network error")
            return {"status": "ok", "data": [1, 2, 3]}

        def api_fallback(endpoint):
            return {"status": "fallback", "data": []}

        wrapped = create_stable_plugin_wrapper(
            "api_client",
            api_call,
            fallback_func=api_fallback,
            resilience_config=ResilienceConfig(max_retries=5),
        )

        result = wrapped("/api/data")
        assert result["status"] == "ok"
        assert attempt == 3

    def test_json_parser_with_normalization(self):
        """Simulate JSON parser handling format variations"""
        responses = [
            {"error": "invalid json"},  # Malformed
            "not valid json at all",  # Very wrong
            {"id": 123, "name": "test"},  # Valid
        ]
        response_index = 0

        def parse_response():
            nonlocal response_index
            response = responses[response_index]
            response_index += 1

            if not isinstance(response, dict):
                raise ValueError("Response must be dict")

            if "id" not in response:
                raise KeyError("Missing id field")

            return response

        engine = ResilienceEngine(config=ResilienceConfig(max_retries=5))
        result = engine.execute_with_resilience(
            parse_response,
            context={"plugin_name": "parser", "function_name": "parse_response"},
        )

        assert result["id"] == 123
        assert result["name"] == "test"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
