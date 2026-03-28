"""Stability framework wrapper integration for Zyte repository discovery plugin.

This module:
1. Wraps RepositoryDiscoveryService with resilience engine
2. Registers custom ZyteAPIErrorClassifier
3. Applies 3-layer configuration
4. Enables observability hooks for Lane D metrics
5. Provides fallback strategies
"""

from typing import Optional, List, Dict, Any, Callable
from functools import wraps
from loguru import logger

from core.stability_framework import (
    create_stable_plugin_wrapper,
    ConfigurationManager,
    ObservabilityCollector,
)
from plugins.zyte_repo_discovery.core.error_classifier import ZyteAPIErrorClassifier
from plugins.zyte_repo_discovery.core.fallback_strategies import (
    ZytePluginFallbackRegistry,
)
from plugins.zyte_repo_discovery.core.resilience_config import (
    create_zyte_resilience_config,
    ZyteResilienceConfiguration,
)


class ZyteStabilityWrapper:
    """Wraps Zyte plugin components with stability framework."""

    def __init__(self, cache=None, config_overrides: Optional[Dict[str, Any]] = None):
        """Initialize wrapper.

        Args:
            cache: Optional RepositoryCache instance for fallback
            config_overrides: Optional configuration overrides
        """
        self.cache = cache
        self.config_overrides = config_overrides or {}
        self.error_classifier = ZyteAPIErrorClassifier()
        self.observability = ObservabilityCollector()
        self.wrapped_methods = {}

        logger.info("ZyteStabilityWrapper initialized")

    def wrap_discovery_service(self, discovery_service) -> Any:
        """Wrap RepositoryDiscoveryService with stability framework.

        Wraps key methods:
        - discover() - Repository discovery with fallback to cache
        - analyze_repos() - Repository analysis with degraded mode

        Args:
            discovery_service: RepositoryDiscoveryService instance

        Returns:
            Wrapped service with resilience enabled
        """
        logger.info("Wrapping RepositoryDiscoveryService with stability framework")

        # Get resilience configuration
        resilience_config = create_zyte_resilience_config(
            config_overrides=self.config_overrides,
        )

        # Wrap discover method
        discovery_service.discover = self._wrap_method(
            original_method=discovery_service.discover,
            method_name="RepositoryDiscoveryService.discover",
            resilience_config=resilience_config,
            fallback_function=self._create_discover_fallback(),
        )

        # Wrap analyze_repos method
        discovery_service.analyze_repos = self._wrap_method(
            original_method=discovery_service.analyze_repos,
            method_name="RepositoryDiscoveryService.analyze_repos",
            resilience_config=resilience_config,
            fallback_function=self._create_analyze_fallback(),
        )

        logger.debug("RepositoryDiscoveryService wrapped successfully")
        return discovery_service

    def wrap_github_scraper(self, scraper) -> Any:
        """Wrap GitHubScraper with stability framework.

        Wraps:
        - scrape_repo_metadata()
        - scrape_dependencies()

        Args:
            scraper: GitHubScraper instance

        Returns:
            Wrapped scraper with resilience enabled
        """
        logger.info("Wrapping GitHubScraper with stability framework")

        resilience_config = create_zyte_resilience_config(
            config_overrides=self.config_overrides,
        )

        # Wrap scrape_repo_metadata
        scraper.scrape_repo_metadata = self._wrap_method(
            original_method=scraper.scrape_repo_metadata,
            method_name="GitHubScraper.scrape_repo_metadata",
            resilience_config=resilience_config,
            fallback_function=self._create_scrape_metadata_fallback(scraper),
        )

        # Wrap scrape_dependencies
        scraper.scrape_dependencies = self._wrap_method(
            original_method=scraper.scrape_dependencies,
            method_name="GitHubScraper.scrape_dependencies",
            resilience_config=resilience_config,
            fallback_function=self._create_scrape_dependencies_fallback(),
        )

        logger.debug("GitHubScraper wrapped successfully")
        return scraper

    def wrap_zyte_client(self, client) -> Any:
        """Wrap ZyteClient with stability framework.

        Wraps:
        - get_html()
        - health_check()

        Args:
            client: ZyteClient instance

        Returns:
            Wrapped client with resilience enabled
        """
        logger.info("Wrapping ZyteClient with stability framework")

        resilience_config = create_zyte_resilience_config(
            config_overrides=self.config_overrides,
        )

        # Wrap get_html
        client.get_html = self._wrap_method(
            original_method=client.get_html,
            method_name="ZyteClient.get_html",
            resilience_config=resilience_config,
            fallback_function=self._create_get_html_fallback(),
        )

        # Wrap health_check
        client.health_check = self._wrap_method(
            original_method=client.health_check,
            method_name="ZyteClient.health_check",
            resilience_config=resilience_config,
            fallback_function=self._create_health_check_fallback(),
        )

        logger.debug("ZyteClient wrapped successfully")
        return client

    # ============================================================================
    # PRIVATE: Wrapper Implementation
    # ============================================================================

    def _wrap_method(
        self,
        original_method: Callable,
        method_name: str,
        resilience_config,
        fallback_function: Optional[Callable] = None,
    ) -> Callable:
        """Wrap a method with resilience framework.

        Args:
            original_method: Original method to wrap
            method_name: Method identifier for logging
            resilience_config: ResilienceConfig to apply
            fallback_function: Fallback function if retries exhausted

        Returns:
            Wrapped method with resilience
        """

        @wraps(original_method)
        async def async_wrapper(*args, **kwargs):
            context = {
                "operation": method_name,
                "args_count": len(args),
                "kwargs_keys": list(kwargs.keys()),
            }

            try:
                # Execute with resilience engine
                result = await create_stable_plugin_wrapper(
                    func=original_method,
                    error_classifier=self.error_classifier,
                    resilience_config=resilience_config,
                    fallback_func=fallback_function,
                    context=context,
                    observability_collector=self.observability,
                )(*args, **kwargs)

                return result

            except Exception as e:
                logger.error(
                    f"Method {method_name} failed after resilience attempts: {e}"
                )
                raise

        @wraps(original_method)
        def sync_wrapper(*args, **kwargs):
            context = {
                "operation": method_name,
                "args_count": len(args),
                "kwargs_keys": list(kwargs.keys()),
            }

            try:
                # Execute with resilience engine
                result = create_stable_plugin_wrapper(
                    func=original_method,
                    error_classifier=self.error_classifier,
                    resilience_config=resilience_config,
                    fallback_func=fallback_function,
                    context=context,
                    observability_collector=self.observability,
                )(*args, **kwargs)

                return result

            except Exception as e:
                logger.error(
                    f"Method {method_name} failed after resilience attempts: {e}"
                )
                raise

        # Return appropriate wrapper based on method nature
        # (This will be sync for most methods, the framework detects async)
        return sync_wrapper

    # ============================================================================
    # FALLBACK FACTORIES
    # ============================================================================

    def _create_discover_fallback(self) -> Callable:
        """Create fallback for discover() method."""

        def fallback(language="python", topics=None, min_stars=0, limit=20, **kwargs):
            from plugins.zyte_repo_discovery.core.fallback_strategies import (
                ZyteDiscoveryFallbacks,
            )

            return ZyteDiscoveryFallbacks.fallback_discover(
                language=language,
                topics=topics,
                min_stars=min_stars,
                limit=limit,
                cache=self.cache,
                **kwargs,
            )

        return fallback

    def _create_analyze_fallback(self) -> Callable:
        """Create fallback for analyze_repos() method."""

        def fallback(repos, **kwargs):
            from plugins.zyte_repo_discovery.core.fallback_strategies import (
                ZyteDiscoveryFallbacks,
            )

            return ZyteDiscoveryFallbacks.fallback_analyze_repos(repos, **kwargs)

        return fallback

    def _create_scrape_metadata_fallback(self, scraper) -> Callable:
        """Create fallback for scrape_repo_metadata() method."""

        def fallback(owner, repo, **kwargs):
            from plugins.zyte_repo_discovery.core.fallback_strategies import (
                ZyteDiscoveryFallbacks,
            )

            return ZyteDiscoveryFallbacks.fallback_scrape_metadata(
                owner=owner,
                repo=repo,
                cache=self.cache,
                **kwargs,
            )

        return fallback

    def _create_scrape_dependencies_fallback(self) -> Callable:
        """Create fallback for scrape_dependencies() method."""

        def fallback(owner, repo, **kwargs):
            from plugins.zyte_repo_discovery.core.fallback_strategies import (
                ZyteDiscoveryFallbacks,
            )

            return ZyteDiscoveryFallbacks.fallback_scrape_dependencies(
                owner=owner,
                repo=repo,
                cache=self.cache,
                **kwargs,
            )

        return fallback

    def _create_get_html_fallback(self) -> Callable:
        """Create fallback for ZyteClient.get_html() method."""

        def fallback(url, **kwargs):
            logger.warning(f"ZyteClient.get_html() fallback for {url}")
            return None  # Safe default - no HTML available

        return fallback

    def _create_health_check_fallback(self) -> Callable:
        """Create fallback for health_check() method."""

        def fallback(**kwargs):
            logger.warning("ZyteClient.health_check() fallback")
            return False  # Service assumed unhealthy

        return fallback

    def get_metrics(self) -> Dict[str, Any]:
        """Get observability metrics collected during operation.

        Returns:
            Dictionary of metrics (exported for Lane D)
        """
        return self.observability.export_for_lane_d()


def wrap_zyte_discovery_plugin(
    discovery_service,
    scraper=None,
    zyte_client=None,
    cache=None,
    config_overrides: Optional[Dict[str, Any]] = None,
) -> tuple:
    """Factory function to wrap all Zyte plugin components.

    Args:
        discovery_service: RepositoryDiscoveryService instance
        scraper: Optional GitHubScraper instance
        zyte_client: Optional ZyteClient instance
        cache: Optional RepositoryCache instance
        config_overrides: Optional configuration overrides

    Returns:
        Tuple of (wrapped_discovery, wrapped_scraper, wrapped_client, wrapper_instance)
    """
    logger.info("Wrapping Zyte repository discovery plugin with stability framework")

    wrapper = ZyteStabilityWrapper(cache=cache, config_overrides=config_overrides)

    wrapped_discovery = wrapper.wrap_discovery_service(discovery_service)
    wrapped_scraper = wrapper.wrap_github_scraper(scraper) if scraper else None
    wrapped_client = wrapper.wrap_zyte_client(zyte_client) if zyte_client else None

    logger.info("Zyte plugin wrapping complete")

    return wrapped_discovery, wrapped_scraper, wrapped_client, wrapper


__all__ = ["ZyteStabilityWrapper", "wrap_zyte_discovery_plugin"]
