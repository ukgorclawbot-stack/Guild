"""
Local Agent Host Stability Tests - Error Scenarios & Framework Integration

Tests for:
- Error classifier (host-specific error detection)
- Fallback strategies (operation-specific recovery)
- Resilience configuration (3-layer config)
- Stability wrapper (framework integration)
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch

from plugins.local_agent_host.core.error_classifier import LocalAgentHostErrorClassifier
from plugins.local_agent_host.core.fallback_strategies import (
    LocalAgentHostFallbacks,
    try_alternate_port,
    graceful_offline_mode,
    safe_offline_state,
    get_default_config,
)
from plugins.local_agent_host.core.resilience_config import (
    Environment,
    LocalAgentHostResilienceConfig,
    create_resilience_config,
    get_operation_timeout,
)
from plugins.local_agent_host.core.stability_wrapper import (
    LocalAgentHostStabilityWrapper,
    create_wrapped_local_agent_host,
)
from core.stability_framework import ErrorCategory, ErrorSeverity


# ============================================================================
# ERROR CLASSIFIER TESTS
# ============================================================================


class TestLocalAgentHostErrorClassifier:
    """Tests for local agent host error classifier."""

    def setup_method(self):
        self.classifier = LocalAgentHostErrorClassifier()

    def test_classify_port_in_use_error(self):
        """Should classify port in use as NETWORK/HIGH."""
        error = Exception("Address already in use")
        classification = self.classifier.classify(error)

        assert classification.category == ErrorCategory.NETWORK
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.is_transient

    def test_classify_dependency_error(self):
        """Should classify import errors as NETWORK/CRITICAL."""
        error = Exception("No module named 'uvicorn'")
        classification = self.classifier.classify(error)

        assert classification.category == ErrorCategory.NETWORK
        assert classification.severity == ErrorSeverity.CRITICAL
        assert not classification.is_transient

    def test_classify_config_error(self):
        """Should classify configuration errors."""
        error = Exception("Configuration file not found")
        classification = self.classifier.classify(error)

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.severity == ErrorSeverity.HIGH

    def test_classify_thread_error(self):
        """Should classify thread errors."""
        error = Exception("Thread startup failed")
        classification = self.classifier.classify(error)

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.severity == ErrorSeverity.HIGH

    def test_classify_timeout_error(self):
        """Should classify timeout errors."""
        error = Exception("Shutdown timeout")
        classification = self.classifier.classify(error)

        assert classification.category == ErrorCategory.TIMEOUT
        assert classification.severity == ErrorSeverity.MEDIUM

    def test_classify_connection_error(self):
        """Should classify connection errors."""
        error = Exception("Connection refused on port 8000")
        classification = self.classifier.classify(error)

        assert classification.category == ErrorCategory.NETWORK
        assert classification.severity in (ErrorSeverity.MEDIUM, ErrorSeverity.HIGH)


# ============================================================================
# FALLBACK STRATEGIES TESTS
# ============================================================================


class TestLocalAgentHostFallbacks:
    """Tests for local agent host fallback strategies."""

    def test_fallback_map_has_all_strategies(self):
        """Should have all registered fallbacks."""
        assert LocalAgentHostFallbacks.has_fallback("port_in_use")
        assert LocalAgentHostFallbacks.has_fallback("startup_failed")
        assert LocalAgentHostFallbacks.has_fallback("dependency_missing")

    def test_get_fallback_returns_callable(self):
        """Should return callable fallback functions."""
        fallback = LocalAgentHostFallbacks.get_fallback("port_in_use")
        assert fallback is not None
        assert callable(fallback)

    def test_try_alternate_port(self):
        """Should suggest alternate ports on port conflict."""
        context = {"port": 8000}
        result = try_alternate_port(context)

        assert result["success"] is False
        assert "alternate_ports" in result
        assert len(result["alternate_ports"]) > 0

    def test_graceful_offline_mode(self):
        """Should enter offline mode on startup failure."""
        context = {}
        result = graceful_offline_mode(context)

        assert result["running"] is False
        assert result["mode"] == "offline"
        assert "Get Status" in result["capabilities"]

    def test_safe_offline_state(self):
        """Should provide offline state when deps missing."""
        result = safe_offline_state()

        assert result["running"] is False
        assert "dependencies" in result["reason"].lower()

    def test_get_default_config(self):
        """Should provide sensible defaults."""
        config = get_default_config()

        assert config["host"] == "127.0.0.1"
        assert config["port"] == 8000
        assert "workers" in config


# ============================================================================
# RESILIENCE CONFIGURATION TESTS
# ============================================================================


class TestLocalAgentHostResilienceConfig:
    """Tests for resilience configuration."""

    def test_dev_config_fails_fast(self):
        """Dev environment should fail fast."""
        config = create_resilience_config(Environment.DEV)

        assert config.timeout_seconds == 5.0
        assert config.max_retries == 1

    def test_staging_config_balanced(self):
        """Staging environment should be balanced."""
        config = create_resilience_config(Environment.STAGING)

        assert config.timeout_seconds == 10.0
        assert config.max_retries == 2

    def test_prod_config_patient(self):
        """Production environment should be patient."""
        config = create_resilience_config(Environment.PROD)

        assert config.timeout_seconds == 15.0
        assert config.max_retries == 3

    def test_get_operation_timeout_startup(self):
        """Should return correct timeout for startup."""
        timeout = get_operation_timeout("startup", Environment.PROD)
        assert timeout == 10.0

    def test_get_operation_timeout_shutdown(self):
        """Should return correct timeout for shutdown."""
        timeout = get_operation_timeout("shutdown", Environment.PROD)
        assert timeout == 5.0

    def test_environment_config_varies(self):
        """Configuration should differ by environment."""
        dev = create_resilience_config(Environment.DEV)
        prod = create_resilience_config(Environment.PROD)

        assert dev.timeout_seconds < prod.timeout_seconds


# ============================================================================
# STABILITY WRAPPER TESTS
# ============================================================================


class TestLocalAgentHostStabilityWrapper:
    """Tests for stability wrapper."""

    def setup_method(self):
        self.wrapper = LocalAgentHostStabilityWrapper(
            environment=Environment.DEV, observability_enabled=True
        )

    @pytest.mark.asyncio
    async def test_wrap_successful_async_operation(self):
        """Should handle successful async operations."""

        async def successful_op():
            return {"running": True, "port": 8000}

        result = await self.wrapper.wrap_async_operation(
            "startup", successful_op, operation_type="startup"
        )

        assert result["running"] is True

    @pytest.mark.asyncio
    async def test_wrap_async_operation_with_fallback(self):
        """Should apply fallback on repeated failures."""

        async def failing_op():
            raise Exception("Startup failed")

        result = await self.wrapper.wrap_async_operation(
            "startup", failing_op, operation_type="startup", fallback_context={}
        )

        # Should have fallen back
        assert result is not None

    def test_wrap_successful_sync_operation(self):
        """Should handle successful sync operations."""

        def successful_op():
            return {"stopped": True}

        result = self.wrapper.wrap_sync_operation(
            "shutdown", successful_op, operation_type="shutdown"
        )

        assert result["stopped"] is True

    def test_wrap_sync_operation_with_fallback(self):
        """Should apply fallback for failed sync operations."""

        def failing_op():
            raise Exception("Shutdown failed")

        result = self.wrapper.wrap_sync_operation(
            "shutdown", failing_op, operation_type="shutdown", fallback_context={}
        )

        # Should have fallen back
        assert result is not None

    def test_apply_fallback_startup_port_error(self):
        """Should apply port-specific fallback for startup."""
        error = Exception("Address already in use: port 8000")
        result = self.wrapper._apply_fallback(
            "startup", "startup", error, {"port": 8000}
        )

        assert result is not None

    def test_apply_fallback_status(self):
        """Should apply status fallback."""
        error = Exception("Server not running")
        result = self.wrapper._apply_fallback("get_status", "status", error, {})

        assert result is not None
        assert "running" in result


# ============================================================================
# FACTORY TESTS
# ============================================================================


class TestLocalAgentHostWrapperFactory:
    """Tests for wrapper factory functions."""

    def test_create_wrapper_default(self):
        """Should create wrapper with default settings."""
        wrapper = create_wrapped_local_agent_host()

        assert wrapper is not None
        assert isinstance(wrapper, LocalAgentHostStabilityWrapper)
        assert wrapper.environment == Environment.PROD

    def test_create_wrapper_dev(self):
        """Should create wrapper with dev environment."""
        wrapper = create_wrapped_local_agent_host(environment=Environment.DEV)

        assert wrapper.environment == Environment.DEV

    def test_create_wrapper_with_observability(self):
        """Should create wrapper with observability enabled."""
        wrapper = create_wrapped_local_agent_host(observability_enabled=True)

        assert wrapper.observability_enabled is True


# ============================================================================
# INTEGRATION TESTS
# ============================================================================


class TestLocalAgentHostIntegration:
    """Integration tests for local agent host stability."""

    @pytest.mark.asyncio
    async def test_end_to_end_successful_startup(self):
        """Should successfully start server end-to-end."""
        wrapper = create_wrapped_local_agent_host(Environment.DEV)

        async def mock_startup():
            return {"running": True, "host": "127.0.0.1", "port": 8000}

        result = await wrapper.wrap_async_operation(
            "startup", mock_startup, operation_type="startup"
        )

        assert result["running"] is True

    @pytest.mark.asyncio
    async def test_end_to_end_failed_startup_with_fallback(self):
        """Should handle startup failure gracefully."""
        wrapper = create_wrapped_local_agent_host(Environment.DEV)

        async def mock_startup():
            raise Exception("Port 8000 already in use")

        result = await wrapper.wrap_async_operation(
            "startup",
            mock_startup,
            operation_type="startup",
            fallback_context={"port": 8000},
        )

        assert result is not None

    def test_classifier_detects_host_errors(self):
        """Classifier should detect host-specific errors."""
        classifier = LocalAgentHostErrorClassifier()

        errors = [
            Exception("Address already in use"),
            Exception("No module named 'uvicorn'"),
            Exception("Configuration file not found"),
            Exception("Thread startup failed"),
        ]

        for error in errors:
            classification = classifier.classify(error)
            assert classification.category in (
                ErrorCategory.NETWORK,
                ErrorCategory.UNEXPECTED_ANSWER,
                ErrorCategory.TIMEOUT,
            )

    def test_config_tuning_per_environment(self):
        """Configuration should be properly tuned."""
        dev = create_resilience_config(Environment.DEV)
        staging = create_resilience_config(Environment.STAGING)
        prod = create_resilience_config(Environment.PROD)

        assert dev.timeout_seconds == 5.0
        assert staging.timeout_seconds == 10.0
        assert prod.timeout_seconds == 15.0

        assert dev.max_retries == 1
        assert staging.max_retries == 2
        assert prod.max_retries == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
