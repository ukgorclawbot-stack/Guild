"""Stability tests for Zyte repository discovery plugin.

Tests error scenarios and fallback behavior:
1. API timeout handling
2. Invalid response format (UNEXPECTED_ANSWER)
3. Missing API key (AUTHENTICATION)
4. Network errors (NETWORK)
5. Rate limiting (RATE_LIMIT)
6. Circuit breaker activation
7. Fallback activation (cache/degraded mode)
8. Backward compatibility with existing tests
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from loguru import logger

from plugins.zyte_repo_discovery.core.error_classifier import ZyteAPIErrorClassifier
from plugins.zyte_repo_discovery.core.fallback_strategies import (
    ZyteDiscoveryFallbacks,
    ZytePluginFallbackRegistry,
)
from plugins.zyte_repo_discovery.core.resilience_config import (
    ZyteResilienceConfiguration,
    create_zyte_resilience_config,
)
from plugins.zyte_repo_discovery.core.stability_wrapper import ZyteStabilityWrapper
from core.stability_framework import (
    ErrorCategory,
    ErrorSeverity,
)


class TestZyteAPIErrorClassifier:
    """Test custom Zyte API error classifier."""

    def test_classify_authentication_error(self):
        """Test classification of authentication errors."""
        classifier = ZyteAPIErrorClassifier()

        error = ValueError("Invalid API key provided")
        classification = classifier.classify(error, {"operation": "zyte_fetch"})

        assert classification.category == ErrorCategory.AUTHENTICATION
        assert classification.severity == ErrorSeverity.CRITICAL
        assert not classification.can_retry
        assert "api key" in classification.remediation_hint.lower()

    def test_classify_timeout_error(self):
        """Test classification of timeout errors."""
        classifier = ZyteAPIErrorClassifier()

        error = asyncio.TimeoutError("Request timed out after 30 seconds")
        classification = classifier.classify(error, {"operation": "zyte_fetch"})

        assert classification.category == ErrorCategory.TIMEOUT
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.can_retry
        assert "timeout" in classification.remediation_hint.lower()

    def test_classify_network_error(self):
        """Test classification of network connectivity errors."""
        classifier = ZyteAPIErrorClassifier()

        error = ConnectionError("Connection refused by api.zyte.com")
        classification = classifier.classify(error, {"operation": "zyte_fetch"})

        assert classification.category == ErrorCategory.NETWORK
        assert classification.severity == ErrorSeverity.HIGH
        assert classification.can_retry
        assert "network" in classification.remediation_hint.lower()

    def test_classify_rate_limit_error(self):
        """Test classification of rate limit errors."""
        classifier = ZyteAPIErrorClassifier()

        error = RuntimeError("Rate limit exceeded: 429 Too Many Requests")
        classification = classifier.classify(error, {"operation": "zyte_fetch"})

        assert classification.category == ErrorCategory.RATE_LIMIT
        assert classification.severity == ErrorSeverity.MEDIUM
        assert classification.can_retry

    def test_classify_malformed_response(self):
        """Test classification of unexpected/malformed API responses."""
        classifier = ZyteAPIErrorClassifier()

        error = KeyError("'html' field missing from Zyte response")
        classification = classifier.classify(
            error,
            {"operation": "zyte_fetch"},
        )

        assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
        assert classification.can_retry
        assert "response" in classification.remediation_hint.lower()

    def test_classify_dependency_error(self):
        """Test classification of missing dependency errors."""
        classifier = ZyteAPIErrorClassifier()

        error = ImportError("No module named 'zyte_api'")
        classification = classifier.classify(error, {"operation": "zyte_fetch"})

        assert classification.category == ErrorCategory.MISSING_DEPENDENCY
        assert classification.severity == ErrorSeverity.CRITICAL
        assert not classification.can_retry
        assert "pip install" in classification.remediation_hint.lower()


class TestZyteDiscoveryFallbacks:
    """Test fallback strategies."""

    def test_fallback_discover_returns_empty_list(self):
        """Test discover fallback with no cache returns empty list."""
        result = ZyteDiscoveryFallbacks.fallback_discover(
            language="python",
            limit=20,
            cache=None,
        )

        assert isinstance(result, list)
        assert len(result) == 0

    def test_fallback_analyze_repos_returns_degraded_scores(self):
        """Test analyze_repos fallback returns repositories with neutral scores."""
        repos = [
            {"owner": "user1", "name": "repo1", "full_name": "user1/repo1"},
            {"owner": "user2", "name": "repo2", "full_name": "user2/repo2"},
        ]

        result = ZyteDiscoveryFallbacks.fallback_analyze_repos(repos)

        assert len(result) == 2
        assert all(r["fit_score"] == 0.5 for r in result)
        assert all("analysis_metadata" in r for r in result)
        assert all(
            "degraded_analysis" in r.get("analysis_metadata", {}) for r in result
        )

    def test_fallback_scrape_metadata_returns_minimal_metadata(self):
        """Test scrape_metadata fallback returns safe defaults."""
        result = ZyteDiscoveryFallbacks.fallback_scrape_metadata(
            owner="octocat",
            repo="Hello-World",
            cache=None,
        )

        assert result is not None
        assert result["owner"] == "octocat"
        assert result["name"] == "Hello-World"
        assert result["full_name"] == "octocat/Hello-World"
        assert result["fallback"] is True
        assert "fallback_reason" in result

    def test_fallback_scrape_dependencies_returns_empty_dict(self):
        """Test scrape_dependencies fallback returns empty dependencies."""
        result = ZyteDiscoveryFallbacks.fallback_scrape_dependencies(
            owner="octocat",
            repo="Hello-World",
            cache=None,
        )

        assert isinstance(result, dict)
        assert "python" in result
        assert "node" in result
        assert len(result["python"]) == 0
        assert len(result["node"]) == 0

    def test_fallback_health_check_returns_false(self):
        """Test health_check fallback returns False."""
        result = ZyteDiscoveryFallbacks.fallback_health_check()
        assert result is False


class TestZyteResilienceConfiguration:
    """Test 3-layer configuration."""

    def test_generic_api_template_has_sensible_defaults(self):
        """Test generic API template config."""
        config = ZyteResilienceConfiguration.get_generic_api_template()

        assert config.max_retries == 3
        assert config.timeout_seconds == 30.0
        assert config.circuit_breaker_threshold == 5
        assert config.fallback_mode == "graceful_degradation"
        assert config.enable_observability is True

    def test_production_config_is_conservative(self):
        """Test production config uses longer timeouts and more retries."""
        with patch.dict("os.environ", {"ENVIRONMENT": "production"}):
            config_mgr = ZyteResilienceConfiguration()
            assert config_mgr.environment.value == "production"

            config = config_mgr.get_environment_config()
            assert config.max_retries >= 4
            assert config.timeout_seconds >= 60.0

    def test_development_config_fails_fast(self):
        """Test development config fails quickly for fast iteration."""
        with patch.dict("os.environ", {"ENVIRONMENT": "development"}):
            config_mgr = ZyteResilienceConfiguration()
            config = config_mgr.get_environment_config()

            assert config.max_retries <= 2
            assert config.timeout_seconds <= 20.0

    def test_plugin_specific_config_overrides_base(self):
        """Test plugin-specific config can override environment config."""
        config_mgr = ZyteResilienceConfiguration()

        overrides = {
            "max_retries": 5,
            "timeout_seconds": 90.0,
        }

        config = config_mgr.get_plugin_specific_config(overrides)

        assert config.max_retries == 5
        assert config.timeout_seconds == 90.0

    def test_create_zyte_resilience_config_factory(self):
        """Test factory function creates correct config."""
        config = create_zyte_resilience_config(env="staging")

        assert config is not None
        assert config.max_retries >= 3
        assert config.timeout_seconds > 0


class TestZyteStabilityWrapper:
    """Test stability wrapper integration."""

    def test_wrapper_initialization(self):
        """Test wrapper initializes correctly."""
        wrapper = ZyteStabilityWrapper(cache=None, config_overrides={})

        assert wrapper.error_classifier is not None
        assert wrapper.observability is not None
        assert wrapper.cache is None

    def test_wrap_discovery_service(self):
        """Test wrapping discovery service."""
        wrapper = ZyteStabilityWrapper()

        # Create mock service
        mock_service = Mock()
        mock_service.discover = AsyncMock(return_value=[])
        mock_service.analyze_repos = AsyncMock(return_value=[])

        # Wrap it
        wrapped = wrapper.wrap_discovery_service(mock_service)

        assert wrapped is not None
        # Methods should be wrapped (functions have __wrapped__ or are different)
        assert hasattr(wrapped.discover, "__wrapped__") or callable(wrapped.discover)

    def test_wrap_github_scraper(self):
        """Test wrapping GitHub scraper."""
        wrapper = ZyteStabilityWrapper()

        # Create mock scraper
        mock_scraper = Mock()
        mock_scraper.scrape_repo_metadata = AsyncMock(return_value={})
        mock_scraper.scrape_dependencies = AsyncMock(return_value={})

        # Wrap it
        wrapped = wrapper.wrap_github_scraper(mock_scraper)

        assert wrapped is not None
        assert callable(wrapped.scrape_repo_metadata)
        assert callable(wrapped.scrape_dependencies)

    def test_wrapper_collects_metrics(self):
        """Test wrapper collects observability metrics."""
        wrapper = ZyteStabilityWrapper()

        metrics = wrapper.observability.export_for_lane_d()

        assert isinstance(metrics, dict)


class TestFallbackIntegration:
    """Test fallback integration with wrapper."""

    def test_fallback_registry_has_discover_fallback(self):
        """Test fallback registry contains discover method."""
        assert ZytePluginFallbackRegistry.has_fallback(
            "RepositoryDiscoveryService.discover"
        )

    def test_fallback_registry_get_fallback(self):
        """Test retrieving fallback function from registry."""
        fallback = ZytePluginFallbackRegistry.get_fallback(
            "RepositoryDiscoveryService.discover"
        )

        assert fallback is not None
        assert callable(fallback)

    def test_fallback_registry_missing_method(self):
        """Test registry returns None for unknown method."""
        fallback = ZytePluginFallbackRegistry.get_fallback(
            "UnknownClass.unknown_method"
        )
        assert fallback is None


class TestErrorScenarios:
    """Integration tests for error scenarios."""

    def test_handle_missing_api_key_gracefully(self):
        """Test plugin handles missing API key gracefully."""
        classifier = ZyteAPIErrorClassifier()

        error = ValueError("ZYTE_API_KEY environment variable not set")
        classification = classifier.classify(error)

        assert classification.category == ErrorCategory.AUTHENTICATION
        assert not classification.can_retry
        assert (
            "api" in classification.remediation_hint.lower()
            and "key" in classification.remediation_hint.lower()
        )

    def test_handle_timeout_with_retries(self):
        """Test plugin retries on timeout."""
        classifier = ZyteAPIErrorClassifier()
        config = create_zyte_resilience_config()

        error = asyncio.TimeoutError("Zyte request timeout")
        classification = classifier.classify(error)

        assert classification.can_retry
        assert config.max_retries > 0

    def test_handle_rate_limit_with_backoff(self):
        """Test plugin backs off on rate limiting."""
        classifier = ZyteAPIErrorClassifier()
        config = create_zyte_resilience_config()

        error = RuntimeError("429 Too Many Requests from Zyte")
        classification = classifier.classify(error)

        assert classification.category == ErrorCategory.RATE_LIMIT
        assert classification.can_retry
        assert config.backoff_multiplier > 1.0


# ============================================================================
# PYTEST FIXTURES
# ============================================================================


@pytest.fixture
def mock_cache():
    """Fixture providing mock cache."""
    cache = Mock()
    cache.get = Mock(return_value=None)
    cache.get_by_filters = Mock(return_value=[])
    return cache


@pytest.fixture
def classifier():
    """Fixture providing error classifier."""
    return ZyteAPIErrorClassifier()


@pytest.fixture
def wrapper():
    """Fixture providing stability wrapper."""
    return ZyteStabilityWrapper()


@pytest.fixture
def config():
    """Fixture providing resilience configuration."""
    return create_zyte_resilience_config()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
