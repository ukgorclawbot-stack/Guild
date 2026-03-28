"""Fallback strategies for Zyte repository discovery operations.

Provides graceful degradation when:
- Zyte API is unavailable
- GitHub scraping fails
- Network connectivity is lost
- Rate limits are exceeded

Fallbacks prioritize:
1. Returning cached results if available
2. Returning partial/degraded results
3. Safe defaults that don't break downstream operations
"""

from typing import Optional, List, Dict, Any
from loguru import logger
from datetime import datetime


class ZyteDiscoveryFallbacks:
    """Fallback functions for Zyte discovery operations."""

    @staticmethod
    def fallback_discover(
        language: str = "python",
        topics: Optional[List[str]] = None,
        min_stars: int = 0,
        limit: int = 20,
        cache=None,
        **kwargs,
    ) -> List[Dict[str, Any]]:
        """Fallback for repository discovery.

        When Zyte/GitHub API fails:
        1. Return cached results (if recent and sufficient)
        2. Return empty list (safe default)

        Args:
            language: Programming language filter
            topics: GitHub topics
            min_stars: Minimum stars
            limit: Max results to return
            cache: Optional RepositoryCache instance
            **kwargs: Additional discovery parameters

        Returns:
            List of repositories (empty if no cache available)
        """
        logger.warning(
            f"Using fallback for discover() | lang={language}, topics={topics}, limit={limit}"
        )

        # Try to get cached results
        if cache:
            try:
                logger.debug("Attempting to retrieve cached discovery results")

                # Build cache query based on filters
                filters = {
                    "language": language,
                    "min_stars": min_stars,
                }
                if topics:
                    filters["topics"] = topics

                cached = cache.get_by_filters(limit=limit, **filters)

                if cached:
                    logger.info(f"Returning {len(cached)} cached repository results")
                    return cached
                else:
                    logger.debug("No cached results matching filters")

            except Exception as e:
                logger.warning(f"Cache retrieval failed in fallback: {e}")

        # If no cache or cache empty, return empty list
        # Downstream code should handle empty results gracefully
        logger.warning(
            "No cached results available - returning empty list for discovery"
        )
        return []

    @staticmethod
    def fallback_analyze_repos(
        repos: List[Dict[str, Any]], **kwargs
    ) -> List[Dict[str, Any]]:
        """Fallback for repository analysis.

        When analysis fails:
        1. Return input repos with minimal scoring
        2. Mark as degraded analysis

        Args:
            repos: List of repositories to analyze
            **kwargs: Additional analysis parameters

        Returns:
            List of repositories with safe default scores
        """
        logger.warning(f"Using fallback for analyze_repos() | repos={len(repos)}")

        analyzed = []
        for repo in repos:
            try:
                # Return repo with safe default scores (neutral/middle values)
                analyzed_repo = dict(repo)
                analyzed_repo.update(
                    {
                        "category": "unknown",
                        "fit_score": 0.5,  # Neutral score
                        "code_quality_score": 0.5,
                        "maturity_score": 0.5,
                        "synergy_score": 0.5,
                        "repurpose_cost_score": 0.5,
                        "dependency_score": 0.5,
                        "suggested_use_case": None,
                        "integration_recommendation": None,
                        "analysis_metadata": {
                            "degraded_analysis": True,
                            "reason": "Fallback due to analysis service unavailability",
                            "fallback_timestamp": datetime.now().isoformat(),
                        },
                    }
                )
                analyzed.append(analyzed_repo)
            except Exception as e:
                logger.error(f"Error processing repo in fallback: {e}")
                continue

        logger.info(f"Returned {len(analyzed)} repositories with degraded analysis")
        return analyzed

    @staticmethod
    def fallback_scrape_metadata(
        owner: str, repo: str, cache=None, **kwargs
    ) -> Optional[Dict[str, Any]]:
        """Fallback for repository metadata scraping.

        When Zyte scraping fails:
        1. Return cached metadata (if available)
        2. Return minimal metadata from basic fields
        3. Return None

        Args:
            owner: Repository owner
            repo: Repository name
            cache: Optional RepositoryCache instance
            **kwargs: Additional scraping parameters

        Returns:
            Metadata dict or None
        """
        logger.warning(f"Using fallback for scrape_metadata() | {owner}/{repo}")

        # Try cache first
        if cache:
            try:
                cached = cache.get(owner, repo)
                if cached:
                    logger.info(f"Returning cached metadata for {owner}/{repo}")
                    return cached
            except Exception as e:
                logger.debug(f"Cache lookup failed: {e}")

        # Return minimal metadata to prevent downstream failures
        logger.debug("Returning minimal metadata as fallback")
        return {
            "owner": owner,
            "name": repo,
            "full_name": f"{owner}/{repo}",
            "url": f"https://github.com/{owner}/{repo}",
            "description": None,
            "language": None,
            "topics": [],
            "license": None,
            "fallback": True,
            "fallback_reason": "Metadata scraping unavailable",
        }

    @staticmethod
    def fallback_scrape_dependencies(
        owner: str, repo: str, cache=None, **kwargs
    ) -> Dict[str, List[str]]:
        """Fallback for dependency scraping.

        When dependency scraping fails:
        1. Return cached dependencies (if available)
        2. Return empty dependency list (safe default)

        Args:
            owner: Repository owner
            repo: Repository name
            cache: Optional RepositoryCache instance
            **kwargs: Additional scraping parameters

        Returns:
            Dictionary with empty dependency lists
        """
        logger.warning(f"Using fallback for scrape_dependencies() | {owner}/{repo}")

        # Try cache
        if cache:
            try:
                cached = cache.get(owner, repo)
                if cached and "dependencies" in cached:
                    logger.info(f"Returning cached dependencies for {owner}/{repo}")
                    return cached["dependencies"]
            except Exception as e:
                logger.debug(f"Cache lookup failed: {e}")

        # Return empty dependencies (safe default)
        # Downstream code should handle empty/missing dependencies
        logger.debug("Returning empty dependencies as fallback")
        return {"python": [], "node": [], "other": [], "fallback": True}

    @staticmethod
    def fallback_health_check(**kwargs) -> bool:
        """Fallback for Zyte health check.

        When health check fails, return False (circuit breaker should activate).

        Returns:
            False (service unhealthy)
        """
        logger.warning("Using fallback for health_check()")
        logger.debug("Health check failed - service assumed unhealthy")
        return False


class ZytePluginFallbackRegistry:
    """Registry mapping plugin methods to their fallback functions."""

    # Maps method signatures to fallback functions
    FALLBACK_MAP = {
        # RepositoryDiscoveryService methods
        "RepositoryDiscoveryService.discover": ZyteDiscoveryFallbacks.fallback_discover,
        "RepositoryDiscoveryService.analyze_repos": ZyteDiscoveryFallbacks.fallback_analyze_repos,
        # GitHubScraper methods
        "GitHubScraper.scrape_metadata": ZyteDiscoveryFallbacks.fallback_scrape_metadata,
        "GitHubScraper.scrape_dependencies": ZyteDiscoveryFallbacks.fallback_scrape_dependencies,
        # ZyteClient methods
        "ZyteClient.health_check": ZyteDiscoveryFallbacks.fallback_health_check,
    }

    @classmethod
    def get_fallback(cls, method_key: str) -> Optional[callable]:
        """Get fallback function for a method.

        Args:
            method_key: Method identifier (e.g., "RepositoryDiscoveryService.discover")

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


__all__ = ["ZyteDiscoveryFallbacks", "ZytePluginFallbackRegistry"]
