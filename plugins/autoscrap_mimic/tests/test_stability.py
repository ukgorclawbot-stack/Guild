"""Stability tests for AutoScrap web scraping plugin.

Tests error scenarios and fallback behavior:
1. HTTP request errors and status codes
2. Connection/network errors
3. Timeout issues
4. Rate limiting and blocking
5. HTML parsing/extraction errors
6. Invalid URL errors
7. Fallback activation (cache/degraded mode)
8. Configuration across environments
"""

import pytest
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from loguru import logger

from plugins.autoscrap_mimic.core.error_classifier import AutoScrapErrorClassifier
from plugins.autoscrap_mimic.core.fallback_strategies import (
    AutoScrapFallbacks,
    AutoScrapFallbackRegistry,
)
from plugins.autoscrap_mimic.core.resilience_config import (
    AutoScrapResilienceConfiguration,
    create_autoscrap_resilience_config,
)
from plugins.autoscrap_mimic.core.stability_wrapper import AutoScrapStabilityWrapper
from core.stability_framework import (
    ErrorCategory,
    ErrorSeverity,
)


class TestAutoScrapErrorClassifier:
    """Test custom AutoScrap error classifier."""

    def test_classify_blocking_error_403(self):
        """Test classification of 403 Forbidden blocking errors."""
        classifier = AutoScrapErrorClassifier()

        error = RuntimeError("HTTP 403: Forbidden")
        classification = classifier.classify(
            error,
            {
                "operation": "scrape_url",
                "url": "https://example.com",
                "status_code": 403,
            },
        )

        assert classification.category == ErrorCategory.AUTHENTICATION
        assert classification.severity == ErrorSeverity.HIGH
        assert not classification.can_retry
        assert "blocking" in classification.remediation_hint.lower()

    def test_classify_cloudflare_blocking(self):
        """Test classification of Cloudflare blocking."""
        classifier = AutoScrapErrorClassifier()

        error = RuntimeError("Cloudflare Challenge Required")
        classification = classifier.classify(
            error, {"operation": "scrape_url", "url": "https://protected.com"}
        )

        assert classification.category == ErrorCategory.AUTHENTICATION
        assert not classification.can_retry

    def test_classify_connection_error(self):
        """Test classification of connection errors."""
        classifier = AutoScrapErrorClassifier()

        error = ConnectionError("Connection refused")
        classification = classifier.classify(
            error, {"operation": "scrape_url", "url": "https://example.com"}
        )

        assert classification.category == ErrorCategory.NETWORK
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.can_retry
        assert "network" in classification.remediation_hint.lower()

    def test_classify_timeout_error(self):
        """Test classification of timeout errors."""
        classifier = AutoScrapErrorClassifier()

        error = TimeoutError("Request timed out after 30 seconds")
        classification = classifier.classify(
            error, {"operation": "scrape_url", "url": "https://slow.example.com"}
        )

        assert classification.category == ErrorCategory.TIMEOUT
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.can_retry
        assert "timeout" in classification.remediation_hint.lower()

    def test_classify_rate_limit_error_429(self):
        """Test classification of 429 rate limit errors."""
        classifier = AutoScrapErrorClassifier()

        error = RuntimeError("HTTP 429: Too Many Requests")
        classification = classifier.classify(
            error,
            {
                "operation": "scrape_url",
                "url": "https://example.com",
                "status_code": 429,
            },
        )

        assert classification.category == ErrorCategory.RATE_LIMIT
        assert classification.severity == ErrorSeverity.MEDIUM
        assert classification.can_retry
        assert "rate" in classification.remediation_hint.lower()

    def test_classify_page_not_found_error(self):
        """Test classification of 404 not found errors."""
        classifier = AutoScrapErrorClassifier()

        error = RuntimeError("HTTP 404: Not Found")
        classification = classifier.classify(
            error,
            {
                "operation": "scrape_url",
                "url": "https://example.com/missing",
                "status_code": 404,
            },
        )

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert not classification.can_retry

    def test_classify_server_error_500(self):
        """Test classification of 500 server errors."""
        classifier = AutoScrapErrorClassifier()

        error = RuntimeError("HTTP 500: Internal Server Error")
        classification = classifier.classify(
            error,
            {
                "operation": "scrape_url",
                "url": "https://example.com",
                "status_code": 500,
            },
        )

        assert classification.category == ErrorCategory.NETWORK
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.can_retry

    def test_classify_parsing_error(self):
        """Test classification of HTML parsing errors."""
        classifier = AutoScrapErrorClassifier()

        error = ValueError("HTML parse error: unexpected end of file")
        classification = classifier.classify(
            error, {"operation": "scrape_url", "url": "https://example.com"}
        )

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.can_retry
        assert "parsing" in classification.remediation_hint.lower()

    def test_classify_invalid_url_error(self):
        """Test classification of invalid URL errors."""
        classifier = AutoScrapErrorClassifier()

        error = ValueError("Invalid URL: malformed")
        classification = classifier.classify(
            error, {"operation": "scrape_url", "url": "not-a-url"}
        )

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert not classification.can_retry
        assert "url" in classification.remediation_hint.lower()

    def test_classify_unknown_error(self):
        """Test classification of unknown errors."""
        classifier = AutoScrapErrorClassifier()

        error = RuntimeError("Something went wrong")
        classification = classifier.classify(
            error, {"operation": "scrape_url", "url": "https://example.com"}
        )

        assert classification.category == ErrorCategory.UNKNOWN
        assert classification.severity == ErrorSeverity.MEDIUM
        assert classification.can_retry


class TestAutoScrapFallbacks:
    """Test fallback strategies."""

    def test_fallback_scrape_url_returns_minimal_result(self):
        """Test scrape_url fallback returns minimal result."""
        result = AutoScrapFallbacks.fallback_scrape_url(
            url="https://example.com",
            cache=None,
        )

        assert result is not None
        assert result["url"] == "https://example.com"
        assert result["fallback"] is True
        assert result["content"] is None
        assert result["confidence_score"] == 0.0

    def test_fallback_scrape_url_returns_cached_value(self):
        """Test scrape_url fallback returns cached result."""
        mock_cache = Mock()
        cached_result = {
            "url": "https://example.com",
            "content": "cached content",
            "title": "Cached Page",
        }
        mock_cache.get = Mock(return_value=cached_result)

        result = AutoScrapFallbacks.fallback_scrape_url(
            url="https://example.com",
            cache=mock_cache,
        )

        assert result is cached_result
        mock_cache.get.assert_called_once_with("https://example.com")

    def test_fallback_batch_scrape_returns_fallback_results(self):
        """Test batch_scrape fallback returns fallback results for all URLs."""
        urls = ["https://example1.com", "https://example2.com"]

        results = AutoScrapFallbacks.fallback_batch_scrape(urls=urls, cache=None)

        assert len(results) == 2
        assert all(r["fallback"] is True for r in results)
        assert all(r["content"] is None for r in results)

    def test_fallback_batch_scrape_with_cache(self):
        """Test batch_scrape fallback uses cache when available."""
        urls = ["https://example1.com", "https://example2.com"]
        mock_cache = Mock()
        mock_cache.get = Mock(
            side_effect=[
                {"url": "https://example1.com", "content": "cached1"},
                None,  # No cache for second URL
            ]
        )

        results = AutoScrapFallbacks.fallback_batch_scrape(urls=urls, cache=mock_cache)

        assert len(results) == 2
        assert results[0]["content"] == "cached1"
        assert results[1]["fallback"] is True

    def test_fallback_get_learned_patterns_returns_empty(self):
        """Test get_learned_patterns fallback returns empty dict."""
        result = AutoScrapFallbacks.fallback_get_learned_patterns()
        assert isinstance(result, dict)
        assert len(result) == 0

    def test_fallback_clear_cache_returns_false(self):
        """Test clear_cache fallback returns False."""
        result = AutoScrapFallbacks.fallback_clear_cache()
        assert result is False

    def test_fallback_health_check_returns_false(self):
        """Test health_check fallback returns False."""
        result = AutoScrapFallbacks.fallback_health_check()
        assert result is False


class TestAutoScrapResilienceConfiguration:
    """Test 3-layer configuration."""

    def test_generic_web_scraping_template_defaults(self):
        """Test generic web scraping template has appropriate defaults."""
        config = AutoScrapResilienceConfiguration.get_generic_web_scraping_template()

        assert config.max_retries == 3
        assert config.timeout_seconds == 30.0
        assert config.backoff_multiplier == 2.0
        assert config.circuit_breaker_threshold == 5
        assert config.max_concurrent_workers == 5
        assert config.min_request_delay_ms == 100

    def test_development_config_fails_fast(self):
        """Test development config fails quickly."""
        with patch.dict("os.environ", {"ENVIRONMENT": "development"}):
            config_mgr = AutoScrapResilienceConfiguration()
            config = config_mgr.get_environment_config()

            assert config.max_retries == 2
            assert config.timeout_seconds == 15.0
            assert config.max_concurrent_workers == 2
            assert config.fallback_mode == "fail_fast"

    def test_staging_config_balanced(self):
        """Test staging config is balanced."""
        with patch.dict("os.environ", {"ENVIRONMENT": "staging"}):
            config_mgr = AutoScrapResilienceConfiguration()
            config = config_mgr.get_environment_config()

            assert config.max_retries == 3
            assert config.timeout_seconds == 25.0
            assert config.max_concurrent_workers == 4

    def test_production_config_conservative(self):
        """Test production config is conservative."""
        with patch.dict("os.environ", {"ENVIRONMENT": "production"}):
            config_mgr = AutoScrapResilienceConfiguration()
            config = config_mgr.get_environment_config()

            assert config.max_retries == 4
            assert config.timeout_seconds == 45.0
            assert config.max_concurrent_workers == 8
            assert config.min_request_delay_ms == 200

    def test_plugin_specific_overrides(self):
        """Test plugin-specific config overrides."""
        config_mgr = AutoScrapResilienceConfiguration()

        overrides = {
            "max_retries": 5,
            "timeout_seconds": 60.0,
            "max_concurrent_workers": 10,
        }

        config = config_mgr.get_plugin_specific_config(overrides)

        assert config.max_retries == 5
        assert config.timeout_seconds == 60.0
        assert config.max_concurrent_workers == 10

    def test_factory_function_development(self):
        """Test factory function creates development config."""
        config = create_autoscrap_resilience_config(env="development")

        assert config is not None
        assert config.max_retries == 2
        assert config.timeout_seconds == 15.0

    def test_factory_function_production(self):
        """Test factory function creates production config."""
        config = create_autoscrap_resilience_config(env="production")

        assert config is not None
        assert config.max_retries == 4
        assert config.timeout_seconds == 45.0


class TestAutoScrapStabilityWrapper:
    """Test stability wrapper."""

    def test_wrapper_initialization(self):
        """Test wrapper initializes correctly."""
        wrapper = AutoScrapStabilityWrapper(cache=None, config_overrides={})

        assert wrapper.error_classifier is not None
        assert wrapper.observability is not None
        assert wrapper.cache is None

    def test_wrapper_with_cache(self):
        """Test wrapper initializes with cache."""
        mock_cache = Mock()
        wrapper = AutoScrapStabilityWrapper(cache=mock_cache)

        assert wrapper.cache is mock_cache

    def test_wrapper_configuration_override(self):
        """Test wrapper respects configuration overrides."""
        overrides = {"max_retries": 10, "timeout_seconds": 60.0}
        wrapper = AutoScrapStabilityWrapper(config_overrides=overrides)

        assert wrapper.config.max_retries == 10
        assert wrapper.config.timeout_seconds == 60.0

    def test_wrapper_collects_metrics(self):
        """Test wrapper collects observability metrics."""
        wrapper = AutoScrapStabilityWrapper()

        metrics = wrapper.get_metrics()

        assert isinstance(metrics, dict)


class TestFallbackIntegration:
    """Test fallback registry integration."""

    def test_registry_has_scrape_url_fallback(self):
        """Test registry contains scrape_url fallback."""
        assert AutoScrapFallbackRegistry.has_fallback(
            "EnhancedAutoScrapPlugin.scrape_url"
        )

    def test_registry_has_batch_scrape_fallback(self):
        """Test registry contains batch_scrape fallback."""
        assert AutoScrapFallbackRegistry.has_fallback(
            "EnhancedAutoScrapPlugin.batch_scrape"
        )

    def test_registry_has_health_check_fallback(self):
        """Test registry contains health_check fallback."""
        assert AutoScrapFallbackRegistry.has_fallback(
            "EnhancedAutoScrapPlugin.health_check"
        )

    def test_registry_get_fallback(self):
        """Test retrieving fallback function."""
        fallback = AutoScrapFallbackRegistry.get_fallback(
            "EnhancedAutoScrapPlugin.scrape_url"
        )

        assert fallback is not None
        assert callable(fallback)

    def test_registry_missing_fallback(self):
        """Test registry returns None for unknown method."""
        fallback = AutoScrapFallbackRegistry.get_fallback("UnknownClass.unknown_method")
        assert fallback is None


class TestErrorScenarios:
    """Integration tests for web scraping error scenarios."""

    def test_handle_blocked_website_gracefully(self):
        """Test plugin handles blocked websites."""
        classifier = AutoScrapErrorClassifier()

        error = RuntimeError("403 Forbidden - Blocked")
        classification = classifier.classify(error, {"status_code": 403})

        assert classification.category == ErrorCategory.AUTHENTICATION
        assert not classification.can_retry

    def test_handle_timeout_with_retries(self):
        """Test plugin retries on timeout."""
        classifier = AutoScrapErrorClassifier()
        config = create_autoscrap_resilience_config()

        error = TimeoutError("Request timed out")
        classification = classifier.classify(error)

        assert classification.can_retry
        assert config.max_retries > 0

    def test_handle_rate_limiting(self):
        """Test plugin handles rate limiting."""
        classifier = AutoScrapErrorClassifier()
        config = create_autoscrap_resilience_config()

        error = RuntimeError("429 Too Many Requests")
        classification = classifier.classify(error, {"status_code": 429})

        assert classification.category == ErrorCategory.RATE_LIMIT
        assert classification.can_retry
        assert config.backoff_multiplier > 1.0

    def test_handle_connection_refused_with_retries(self):
        """Test plugin retries on connection refused."""
        classifier = AutoScrapErrorClassifier()
        config = create_autoscrap_resilience_config()

        error = ConnectionError("Connection refused")
        classification = classifier.classify(error)

        assert classification.can_retry
        assert config.max_retries > 0

    def test_handle_parsing_error_gracefully(self):
        """Test plugin handles parsing errors gracefully."""
        classifier = AutoScrapErrorClassifier()

        error = ValueError("HTML parse error")
        classification = classifier.classify(error)

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.can_retry


# ============================================================================
# PYTEST FIXTURES
# ============================================================================


@pytest.fixture
def mock_cache():
    """Fixture providing mock cache."""
    cache = Mock()
    cache.get = Mock(return_value=None)
    return cache


@pytest.fixture
def classifier():
    """Fixture providing error classifier."""
    return AutoScrapErrorClassifier()


@pytest.fixture
def wrapper():
    """Fixture providing stability wrapper."""
    return AutoScrapStabilityWrapper()


@pytest.fixture
def config():
    """Fixture providing resilience configuration."""
    return create_autoscrap_resilience_config()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
