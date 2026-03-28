"""Fallback strategies for AutoScrap web scraping operations.

Provides graceful degradation when:
- Website is unreachable or timing out
- Request is being blocked or rate limited
- HTML parsing/content extraction fails
- Connection issues prevent scraping
"""

from typing import Optional, Dict, Any, List
from loguru import logger
from datetime import datetime


class AutoScrapFallbacks:
    """Fallback functions for AutoScrap web scraping operations."""

    @staticmethod
    def fallback_scrape_url(
        url: str, cache=None, extract_patterns: List[str] = None, **kwargs
    ) -> Dict[str, Any]:
        """Fallback for scrape_url operation.

        When website is unreachable or blocked:
        1. Return cached scraping result (if available)
        2. Return minimal/empty result with fallback flag

        Args:
            url: URL to scrape
            cache: Optional cache instance
            extract_patterns: Extraction patterns (ignored in fallback)
            **kwargs: Additional parameters

        Returns:
            Scraping result dict (with fallback flag)
        """
        logger.warning(f"Using fallback for scrape_url({url})")

        # Try cache first
        if cache:
            try:
                cached_result = cache.get(url)
                if cached_result:
                    logger.info(f"Returning cached scraping result for {url}")
                    return cached_result
            except Exception as e:
                logger.debug(f"Cache retrieval failed: {e}")

        # Return minimal result with fallback flag
        logger.warning(f"No cached result available for {url}")
        return {
            "url": url,
            "content": None,
            "title": None,
            "extracted_data": {},
            "metadata": {},
            "execution_time": 0.0,
            "cached": False,
            "fallback": True,
            "fallback_reason": "Website unreachable or scraping failed",
            "confidence_score": 0.0,
            "extracted_entities": {},
        }

    @staticmethod
    def fallback_batch_scrape(
        urls: List[str], cache=None, **kwargs
    ) -> List[Dict[str, Any]]:
        """Fallback for batch_scrape operation.

        When batch scraping fails:
        1. Return cached results for available URLs
        2. Return empty results for unavailable URLs

        Args:
            urls: List of URLs to scrape
            cache: Optional cache instance
            **kwargs: Additional parameters

        Returns:
            List of scraping results (some may have fallback flag)
        """
        logger.warning(f"Using fallback for batch_scrape({len(urls)} URLs)")

        results = []

        for url in urls:
            # Try cache
            if cache:
                try:
                    cached_result = cache.get(url)
                    if cached_result:
                        logger.debug(f"Using cached result for {url}")
                        results.append(cached_result)
                        continue
                except Exception as e:
                    logger.debug(f"Cache lookup failed for {url}: {e}")

            # Fallback result
            logger.warning(f"No cached result for {url}, returning fallback")
            results.append(
                {
                    "url": url,
                    "content": None,
                    "title": None,
                    "extracted_data": {},
                    "metadata": {},
                    "execution_time": 0.0,
                    "cached": False,
                    "fallback": True,
                    "fallback_reason": "Batch scraping failed",
                    "confidence_score": 0.0,
                    "extracted_entities": {},
                }
            )

        logger.info(f"Batch fallback complete: {len(results)} results")
        return results

    @staticmethod
    def fallback_get_learned_patterns(**kwargs) -> Dict[str, List[Dict[str, Any]]]:
        """Fallback for get_learned_patterns operation.

        When pattern retrieval fails, return empty patterns.

        Returns:
            Empty patterns dict
        """
        logger.warning("Using fallback for get_learned_patterns()")
        return {}

    @staticmethod
    def fallback_clear_cache(**kwargs) -> bool:
        """Fallback for clear_cache operation.

        When cache clear fails, return False.

        Returns:
            False (cache clear failed)
        """
        logger.warning("Using fallback for clear_cache()")
        return False

    @staticmethod
    def fallback_health_check(**kwargs) -> bool:
        """Fallback for health_check operation.

        When health check fails, return False.

        Returns:
            False (service unhealthy)
        """
        logger.warning("Using fallback for health_check()")
        return False


class AutoScrapFallbackRegistry:
    """Registry mapping AutoScrap methods to their fallback functions."""

    FALLBACK_MAP = {
        "EnhancedAutoScrapPlugin.scrape_url": AutoScrapFallbacks.fallback_scrape_url,
        "EnhancedAutoScrapPlugin.batch_scrape": AutoScrapFallbacks.fallback_batch_scrape,
        "EnhancedAutoScrapPlugin.get_learned_patterns": AutoScrapFallbacks.fallback_get_learned_patterns,
        "EnhancedAutoScrapPlugin.clear_cache": AutoScrapFallbacks.fallback_clear_cache,
        "EnhancedAutoScrapPlugin.health_check": AutoScrapFallbacks.fallback_health_check,
    }

    @classmethod
    def get_fallback(cls, method_key: str) -> Optional[callable]:
        """Get fallback function for a method.

        Args:
            method_key: Method identifier (e.g., "EnhancedAutoScrapPlugin.scrape_url")

        Returns:
            Fallback function or None
        """
        return cls.FALLBACK_MAP.get(method_key)

    @classmethod
    def has_fallback(cls, method_key: str) -> bool:
        """Check if fallback exists for method.

        Args:
            method_key: Method identifier

        Returns:
            True if fallback exists
        """
        return method_key in cls.FALLBACK_MAP


__all__ = ["AutoScrapFallbacks", "AutoScrapFallbackRegistry"]
