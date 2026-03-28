"""Stability tests for Home Assistant plugin.

Tests error scenarios and fallback behavior:
1. Authentication token errors
2. Connection/network errors (server unavailable)
3. Timeout issues
4. Rate limiting
5. Invalid entity/service requests
6. Malformed API responses
7. Fallback activation (cache/degraded mode)
8. Backward compatibility with existing tests
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from loguru import logger

from plugins.home_assistant.core.error_classifier import HomeAssistantErrorClassifier
from plugins.home_assistant.core.fallback_strategies import (
    HomeAssistantFallbacks,
    HomeAssistantFallbackRegistry,
)
from plugins.home_assistant.core.resilience_config import (
    HomeAssistantResilienceConfiguration,
    create_ha_resilience_config,
)
from plugins.home_assistant.core.stability_wrapper import HomeAssistantStabilityWrapper
from core.stability_framework import (
    ErrorCategory,
    ErrorSeverity,
)


class TestHomeAssistantErrorClassifier:
    """Test custom Home Assistant error classifier."""

    def test_classify_authentication_error_invalid_token(self):
        """Test classification of invalid token errors."""
        classifier = HomeAssistantErrorClassifier()

        error = ValueError("Invalid Home Assistant token")
        classification = classifier.classify(error, {"operation": "get_state"})

        assert classification.category == ErrorCategory.AUTHENTICATION
        assert classification.severity == ErrorSeverity.CRITICAL
        assert not classification.can_retry
        assert "token" in classification.remediation_hint.lower()

    def test_classify_authentication_error_unauthorized(self):
        """Test classification of 401 unauthorized errors."""
        classifier = HomeAssistantErrorClassifier()

        error = PermissionError("401 Unauthorized")
        classification = classifier.classify(error, {"operation": "call_service"})

        assert classification.category == ErrorCategory.AUTHENTICATION
        assert classification.severity == ErrorSeverity.CRITICAL
        assert not classification.can_retry

    def test_classify_connection_error_refused(self):
        """Test classification of connection refused errors."""
        classifier = HomeAssistantErrorClassifier()

        error = ConnectionError("Connection refused at localhost:8123")
        classification = classifier.classify(error, {"operation": "get_state"})

        assert classification.category == ErrorCategory.NETWORK
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.can_retry
        assert "connect" in classification.remediation_hint.lower()

    def test_classify_connection_error_host_not_found(self):
        """Test classification of host not found errors."""
        classifier = HomeAssistantErrorClassifier()

        error = OSError("Name or service not known")
        classification = classifier.classify(error, {"operation": "check_health"})

        assert classification.category == ErrorCategory.NETWORK
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.can_retry

    def test_classify_timeout_error(self):
        """Test classification of timeout errors."""
        classifier = HomeAssistantErrorClassifier()

        error = TimeoutError("Request timed out after 15 seconds")
        classification = classifier.classify(error, {"operation": "call_service"})

        assert classification.category == ErrorCategory.TIMEOUT
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.can_retry
        assert "timeout" in classification.remediation_hint.lower()

    def test_classify_rate_limit_error(self):
        """Test classification of rate limit errors."""
        classifier = HomeAssistantErrorClassifier()

        error = RuntimeError("Rate limit exceeded: 429 Too Many Requests")
        classification = classifier.classify(error, {"operation": "get_state"})

        assert classification.category == ErrorCategory.RATE_LIMIT
        assert classification.severity == ErrorSeverity.MEDIUM
        assert classification.can_retry
        assert "rate" in classification.remediation_hint.lower()

    def test_classify_entity_not_found_error(self):
        """Test classification of invalid entity errors."""
        classifier = HomeAssistantErrorClassifier()

        error = KeyError("Entity not found: light.nonexistent")
        classification = classifier.classify(error, {"operation": "get_state"})

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.severity == ErrorSeverity.MEDIUM
        assert not classification.can_retry
        assert "entity" in classification.remediation_hint.lower()

    def test_classify_unknown_service_error(self):
        """Test classification of unknown service errors."""
        classifier = HomeAssistantErrorClassifier()

        error = ValueError("Unknown service: fake_domain.fake_service")
        classification = classifier.classify(error, {"operation": "call_service"})

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.severity == ErrorSeverity.MEDIUM
        assert not classification.can_retry

    def test_classify_malformed_json_response(self):
        """Test classification of malformed JSON responses."""
        classifier = HomeAssistantErrorClassifier()

        error = ValueError("JSON parse error: Expecting value")
        classification = classifier.classify(error, {"operation": "get_state"})

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.can_retry
        assert "response" in classification.remediation_hint.lower()

    def test_classify_malformed_keyerror_response(self):
        """Test classification of KeyError from missing response fields."""
        classifier = HomeAssistantErrorClassifier()

        error = KeyError("'state' key missing from response")
        classification = classifier.classify(error, {"operation": "get_state"})

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.can_retry

    def test_classify_unknown_error(self):
        """Test classification of unknown/generic errors."""
        classifier = HomeAssistantErrorClassifier()

        error = RuntimeError("Something went wrong")
        classification = classifier.classify(error, {"operation": "get_state"})

        assert classification.category == ErrorCategory.UNKNOWN
        assert classification.severity == ErrorSeverity.MEDIUM
        assert classification.can_retry


class TestHomeAssistantFallbacks:
    """Test fallback strategies."""

    def test_fallback_get_state_returns_none_without_cache(self):
        """Test get_state fallback returns None when no cache."""
        result = HomeAssistantFallbacks.fallback_get_state(
            entity_id="light.bedroom",
            cache=None,
        )

        assert result is None

    def test_fallback_get_state_returns_cached_value(self):
        """Test get_state fallback returns cached state."""
        mock_cache = Mock()
        mock_cache.get = Mock(
            return_value={"state": "on", "entity_id": "light.bedroom"}
        )

        result = HomeAssistantFallbacks.fallback_get_state(
            entity_id="light.bedroom",
            cache=mock_cache,
        )

        assert result is not None
        assert result["state"] == "on"
        assert result["entity_id"] == "light.bedroom"
        mock_cache.get.assert_called_once_with("light.bedroom")

    def test_fallback_get_state_handles_cache_error(self):
        """Test get_state fallback handles cache errors gracefully."""
        mock_cache = Mock()
        mock_cache.get = Mock(side_effect=Exception("Cache error"))

        result = HomeAssistantFallbacks.fallback_get_state(
            entity_id="light.bedroom",
            cache=mock_cache,
        )

        assert result is None

    def test_fallback_call_service_returns_false_without_queue(self):
        """Test call_service fallback returns False when no queue available."""
        result = HomeAssistantFallbacks.fallback_call_service(
            domain="light",
            service="turn_on",
            service_data={"entity_id": "light.bedroom"},
            cache=None,
        )

        assert result is False

    def test_fallback_call_service_queues_operation(self):
        """Test call_service fallback queues operation when cache available."""
        mock_cache = Mock()
        mock_cache.queue_operation = Mock()

        result = HomeAssistantFallbacks.fallback_call_service(
            domain="light",
            service="turn_on",
            service_data={"entity_id": "light.bedroom"},
            cache=mock_cache,
        )

        assert result is True
        mock_cache.queue_operation.assert_called_once()

    def test_fallback_call_service_handles_queue_error(self):
        """Test call_service fallback handles queue errors gracefully."""
        mock_cache = Mock()
        mock_cache.queue_operation = Mock(side_effect=Exception("Queue error"))

        result = HomeAssistantFallbacks.fallback_call_service(
            domain="light",
            service="turn_on",
            service_data={"entity_id": "light.bedroom"},
            cache=mock_cache,
        )

        assert result is False

    def test_fallback_check_health_returns_false(self):
        """Test check_health fallback returns False."""
        result = HomeAssistantFallbacks.fallback_check_health()
        assert result is False

    def test_fallback_list_entities_returns_empty_list(self):
        """Test list_entities fallback returns empty list."""
        result = HomeAssistantFallbacks.fallback_list_entities()
        assert isinstance(result, list)
        assert len(result) == 0


class TestHomeAssistantResilienceConfiguration:
    """Test 3-layer configuration."""

    def test_generic_local_api_template_has_sensible_defaults(self):
        """Test generic local API template config."""
        config = HomeAssistantResilienceConfiguration.get_generic_local_api_template()

        assert config.max_retries == 3
        assert config.timeout_seconds == 15.0
        assert config.circuit_breaker_threshold == 5
        assert config.fallback_mode == "graceful_degradation"
        assert config.enable_observability is True

    def test_production_config_is_conservative(self):
        """Test production config uses longer timeouts for slow HA."""
        with patch.dict("os.environ", {"ENVIRONMENT": "production"}):
            config_mgr = HomeAssistantResilienceConfiguration()
            assert config_mgr.environment.value == "production"

            config = config_mgr.get_environment_config()
            assert config.max_retries >= 4
            assert config.timeout_seconds >= 20.0

    def test_development_config_fails_fast(self):
        """Test development config fails quickly for fast iteration."""
        with patch.dict("os.environ", {"ENVIRONMENT": "development"}):
            config_mgr = HomeAssistantResilienceConfiguration()
            config = config_mgr.get_environment_config()

            assert config.max_retries <= 2
            assert config.timeout_seconds <= 10.0

    def test_staging_config_balanced(self):
        """Test staging config provides balanced settings."""
        with patch.dict("os.environ", {"ENVIRONMENT": "staging"}):
            config_mgr = HomeAssistantResilienceConfiguration()
            config = config_mgr.get_environment_config()

            # Should be between development and production
            assert config.max_retries >= 3
            assert config.timeout_seconds >= 15.0

    def test_plugin_specific_config_overrides_base(self):
        """Test plugin-specific config can override environment config."""
        config_mgr = HomeAssistantResilienceConfiguration()

        overrides = {
            "max_retries": 5,
            "timeout_seconds": 25.0,
        }

        config = config_mgr.get_plugin_specific_config(overrides)

        assert config.max_retries == 5
        assert config.timeout_seconds == 25.0

    def test_create_ha_resilience_config_factory_dev(self):
        """Test factory function creates correct development config."""
        config = create_ha_resilience_config(env="development")

        assert config is not None
        assert config.max_retries <= 2
        assert config.timeout_seconds <= 10.0

    def test_create_ha_resilience_config_factory_production(self):
        """Test factory function creates correct production config."""
        config = create_ha_resilience_config(env="production")

        assert config is not None
        assert config.max_retries >= 4
        assert config.timeout_seconds >= 20.0

    def test_backoff_multiplier_configured(self):
        """Test backoff multiplier is configured for retries."""
        config = create_ha_resilience_config()

        assert config.backoff_multiplier > 1.0
        assert config.backoff_multiplier <= 2.0


class TestHomeAssistantStabilityWrapper:
    """Test stability wrapper integration."""

    def test_wrapper_initialization(self):
        """Test wrapper initializes correctly."""
        wrapper = HomeAssistantStabilityWrapper(cache=None, config_overrides={})

        assert wrapper.error_classifier is not None
        assert wrapper.observability is not None
        assert wrapper.cache is None

    def test_wrapper_with_custom_cache(self):
        """Test wrapper initializes with custom cache."""
        mock_cache = Mock()
        wrapper = HomeAssistantStabilityWrapper(cache=mock_cache, config_overrides={})

        assert wrapper.cache is mock_cache

    def test_wrap_connector_initialization(self):
        """Test wrapping HomeAssistantConnector."""
        wrapper = HomeAssistantStabilityWrapper()

        # Create mock connector
        mock_connector = Mock()
        mock_connector.get_state = Mock(return_value={"state": "on"})
        mock_connector.call_service = Mock(return_value=True)
        mock_connector.check_health = Mock(return_value=True)

        # Wrap it
        wrapped = wrapper.wrap_connector(mock_connector)

        assert wrapped is not None
        assert callable(wrapped.get_state) or hasattr(wrapped, "get_state")

    def test_wrap_client_initialization(self):
        """Test wrapping HomeMerlinClient."""
        wrapper = HomeAssistantStabilityWrapper()

        # Create mock client
        mock_client = Mock()
        mock_client.get_state = Mock(return_value={"state": "off"})
        mock_client.call_service = Mock(return_value=True)
        mock_client.check_health = Mock(return_value=True)

        # Wrap it
        wrapped = wrapper.wrap_client(mock_client)

        assert wrapped is not None
        assert callable(wrapped.get_state) or hasattr(wrapped, "get_state")

    def test_wrapper_collects_metrics(self):
        """Test wrapper collects observability metrics."""
        wrapper = HomeAssistantStabilityWrapper()

        metrics = wrapper.observability.export_for_lane_d()

        assert isinstance(metrics, dict)


class TestFallbackIntegration:
    """Test fallback integration with wrapper."""

    def test_fallback_registry_has_connector_get_state(self):
        """Test fallback registry contains connector.get_state method."""
        assert HomeAssistantFallbackRegistry.has_fallback(
            "HomeAssistantConnector.get_state"
        )

    def test_fallback_registry_has_connector_call_service(self):
        """Test fallback registry contains connector.call_service method."""
        assert HomeAssistantFallbackRegistry.has_fallback(
            "HomeAssistantConnector.call_service"
        )

    def test_fallback_registry_has_connector_check_health(self):
        """Test fallback registry contains connector.check_health method."""
        assert HomeAssistantFallbackRegistry.has_fallback(
            "HomeAssistantConnector.check_health"
        )

    def test_fallback_registry_has_client_methods(self):
        """Test fallback registry contains client methods."""
        assert HomeAssistantFallbackRegistry.has_fallback("HomeMerlinClient.get_state")
        assert HomeAssistantFallbackRegistry.has_fallback(
            "HomeMerlinClient.call_service"
        )
        assert HomeAssistantFallbackRegistry.has_fallback(
            "HomeMerlinClient.check_health"
        )

    def test_fallback_registry_get_fallback(self):
        """Test retrieving fallback function from registry."""
        fallback = HomeAssistantFallbackRegistry.get_fallback(
            "HomeAssistantConnector.get_state"
        )

        assert fallback is not None
        assert callable(fallback)

    def test_fallback_registry_missing_method(self):
        """Test registry returns None for unknown method."""
        fallback = HomeAssistantFallbackRegistry.get_fallback(
            "UnknownClass.unknown_method"
        )
        assert fallback is None


class TestErrorScenarios:
    """Integration tests for error scenarios."""

    def test_handle_missing_token_gracefully(self):
        """Test plugin handles missing token gracefully."""
        classifier = HomeAssistantErrorClassifier()

        error = ValueError("HOME_ASSISTANT_TOKEN not set")
        classification = classifier.classify(error)

        assert classification.category == ErrorCategory.AUTHENTICATION
        assert not classification.can_retry
        assert "token" in classification.remediation_hint.lower()

    def test_handle_connection_refused_with_retries(self):
        """Test plugin retries on connection refused."""
        classifier = HomeAssistantErrorClassifier()
        config = create_ha_resilience_config()

        error = ConnectionError("Connection refused")
        classification = classifier.classify(error)

        assert classification.can_retry
        assert config.max_retries > 0

    def test_handle_timeout_with_backoff(self):
        """Test plugin backs off on timeout."""
        classifier = HomeAssistantErrorClassifier()
        config = create_ha_resilience_config()

        error = TimeoutError("Request timed out")
        classification = classifier.classify(error)

        assert classification.can_retry
        assert classification.category == ErrorCategory.TIMEOUT
        assert config.backoff_multiplier > 1.0

    def test_handle_rate_limit_with_backoff(self):
        """Test plugin backs off on rate limiting."""
        classifier = HomeAssistantErrorClassifier()
        config = create_ha_resilience_config()

        error = RuntimeError("429 Too Many Requests")
        classification = classifier.classify(error)

        assert classification.category == ErrorCategory.RATE_LIMIT
        assert classification.can_retry
        assert config.backoff_multiplier > 1.0

    def test_handle_invalid_entity_gracefully(self):
        """Test plugin handles invalid entity requests."""
        classifier = HomeAssistantErrorClassifier()

        error = KeyError("Entity not found: light.invalid")
        classification = classifier.classify(error)

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert not classification.can_retry
        assert "entity" in classification.remediation_hint.lower()


# ============================================================================
# PYTEST FIXTURES
# ============================================================================


@pytest.fixture
def mock_cache():
    """Fixture providing mock cache."""
    cache = Mock()
    cache.get = Mock(return_value=None)
    cache.queue_operation = Mock()
    return cache


@pytest.fixture
def classifier():
    """Fixture providing error classifier."""
    return HomeAssistantErrorClassifier()


@pytest.fixture
def wrapper():
    """Fixture providing stability wrapper."""
    return HomeAssistantStabilityWrapper()


@pytest.fixture
def config():
    """Fixture providing resilience configuration."""
    return create_ha_resilience_config()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
