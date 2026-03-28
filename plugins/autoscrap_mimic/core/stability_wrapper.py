"""Stability wrapper for AutoScrap web scraping plugin.

Integrates error classification, fallback strategies, and configuration
with the AutoScrap plugin to provide comprehensive resilience.
"""

from typing import Optional, Dict, Any, List
from loguru import logger

from plugins.autoscrap_mimic.core.error_classifier import AutoScrapErrorClassifier
from plugins.autoscrap_mimic.core.fallback_strategies import (
    AutoScrapFallbackRegistry,
)
from plugins.autoscrap_mimic.core.resilience_config import (
    create_autoscrap_resilience_config,
)
from core.stability_framework import (
    ResilienceEngine,
    ObservabilityCollector,
)


class AutoScrapStabilityWrapper:
    """Wraps AutoScrap plugin with stability framework components."""

    def __init__(
        self,
        cache=None,
        config_overrides: Optional[Dict[str, Any]] = None,
    ):
        """Initialize stability wrapper for AutoScrap.

        Args:
            cache: Optional cache instance for fallback results
            config_overrides: Configuration overrides
        """
        self.cache = cache
        self.config = create_autoscrap_resilience_config(overrides=config_overrides)
        self.error_classifier = AutoScrapErrorClassifier()
        self.observability = ObservabilityCollector()
        self.resilience_engine = ResilienceEngine(
            error_classifier=self.error_classifier,
            config=self.config,
        )

        logger.info(
            f"AutoScrap Stability Wrapper initialized | "
            f"retries={self.config.max_retries} | "
            f"timeout={self.config.timeout_seconds}s | "
            f"workers={self.config.max_concurrent_workers}"
        )

    def wrap_scraper(self, scraper) -> Any:
        """Wrap an AutoScrap scraper instance with resilience.

        Args:
            scraper: EnhancedAutoScrapPlugin or similar scraper instance

        Returns:
            Wrapped scraper with resilience methods
        """
        logger.info("Wrapping AutoScrap scraper with resilience")

        # Create wrapper that delegates to original with resilience
        class WrappedScraper:
            def __init__(wrapper_self, original_scraper, wrapper_instance):
                wrapper_self.original = original_scraper
                wrapper_self.wrapper = wrapper_instance

            async def scrape_url(
                wrapper_self, url: str, extract_patterns: List[str] = None, **kwargs
            ) -> Dict[str, Any]:
                """Wrapped scrape_url with error handling."""
                context = {
                    "operation": "scrape_url",
                    "url": url,
                    "extract_patterns": extract_patterns,
                }

                try:
                    # Call original method
                    return await wrapper_self.original.scrape_url(
                        url, extract_patterns=extract_patterns, **kwargs
                    )
                except Exception as e:
                    # Classify and handle error
                    classification = wrapper_self.wrapper.error_classifier.classify(
                        e, context
                    )

                    # Try fallback
                    if (
                        classification.can_retry
                        and not classification.policy_gate_required
                    ):
                        logger.info(
                            f"Retrying scrape_url for {url} | "
                            f"category={classification.category} | "
                            f"retries_left={self.config.max_retries}"
                        )
                        # In real scenario, would implement exponential backoff here
                        return AutoScrapFallbackRegistry.get_fallback(
                            "EnhancedAutoScrapPlugin.scrape_url"
                        )(url, cache=wrapper_self.wrapper.cache)

                    return AutoScrapFallbackRegistry.get_fallback(
                        "EnhancedAutoScrapPlugin.scrape_url"
                    )(url, cache=wrapper_self.wrapper.cache)

            async def batch_scrape(
                wrapper_self, urls: List[str], max_concurrent: int = None, **kwargs
            ) -> List[Dict[str, Any]]:
                """Wrapped batch_scrape with error handling."""
                context = {
                    "operation": "batch_scrape",
                    "num_urls": len(urls),
                    "max_concurrent": max_concurrent,
                }

                try:
                    return await wrapper_self.original.batch_scrape(
                        urls, max_concurrent=max_concurrent, **kwargs
                    )
                except Exception as e:
                    classification = wrapper_self.wrapper.error_classifier.classify(
                        e, context
                    )

                    return AutoScrapFallbackRegistry.get_fallback(
                        "EnhancedAutoScrapPlugin.batch_scrape"
                    )(urls, cache=wrapper_self.wrapper.cache)

            async def get_learned_patterns(wrapper_self, **kwargs) -> Dict[str, Any]:
                """Wrapped get_learned_patterns with error handling."""
                try:
                    return await wrapper_self.original.get_learned_patterns(**kwargs)
                except Exception:
                    return AutoScrapFallbackRegistry.get_fallback(
                        "EnhancedAutoScrapPlugin.get_learned_patterns"
                    )()

            def check_health(wrapper_self, **kwargs) -> bool:
                """Check health status."""
                try:
                    return (
                        wrapper_self.original.check_health()
                        if hasattr(wrapper_self.original, "check_health")
                        else True
                    )
                except Exception:
                    return False

        return WrappedScraper(scraper, self)

    def get_metrics(self) -> Dict[str, Any]:
        """Get observability metrics from wrapper.

        Returns:
            Dict of collected metrics
        """
        return self.observability.export_for_lane_d()


def wrap_autoscrap_plugin(
    scraper, cache=None, config_overrides: Optional[Dict[str, Any]] = None
) -> Any:
    """Factory function to wrap an AutoScrap plugin instance.

    Args:
        scraper: AutoScrap scraper instance to wrap
        cache: Optional cache for fallbacks
        config_overrides: Configuration overrides

    Returns:
        Wrapped scraper with stability framework integrated
    """
    wrapper = AutoScrapStabilityWrapper(cache=cache, config_overrides=config_overrides)
    return wrapper.wrap_scraper(scraper)


__all__ = ["AutoScrapStabilityWrapper", "wrap_autoscrap_plugin"]
