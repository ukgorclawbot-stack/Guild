"""Repository discovery service - main orchestrator."""

import json
from pathlib import Path
import os
from typing import Optional, List, Dict, Any
import math
import requests
from loguru import logger
from plugins.zyte_repo_discovery.core.zyte_client import ZyteClient
from plugins.zyte_repo_discovery.core.github_scraper import GitHubScraper
from plugins.zyte_repo_discovery.core.repo_analyzer import (
    RepositoryAnalyzer,
    AnalysisResult,
)
from plugins.zyte_repo_discovery.services.cache import RepositoryCache


class RepositoryDiscoveryService:
    """Orchestrates repository discovery and analysis."""

    def __init__(self, config):
        """Initialize discovery service.

        Args:
            config: AAS configuration object
        """
        self.config = config

        # Resolve configuration from dict, AASConfig, or config.yaml
        zyte_config = {}
        analysis_config = {}
        cache_config = {}
        plugin_cfg = {}

        try:
            # Dict-like config path
            if hasattr(config, "get"):
                zyte_config = config.get("zyte_repo_discovery.zyte", {}) or {}
                analysis_config = config.get("zyte_repo_discovery.analysis", {}) or {}
                cache_config = config.get("zyte_repo_discovery.caching", {}) or {}
                plugin_cfg = config.get("zyte_repo_discovery", {}) or {}
            else:
                # Attempt to load from config.yaml plugins section
                import yaml  # type: ignore

                cfg_path = Path("config.yaml")
                if cfg_path.exists():
                    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
                    plugins = raw.get("plugins", {}) or {}
                    plugin_cfg = plugins.get("zyte_repo_discovery", {}) or {}
                    zyte_config = plugin_cfg.get("zyte", {}) or {}
                    analysis_config = plugin_cfg.get("analysis", {}) or {}
                    cache_config = plugin_cfg.get("caching", {}) or {}
        except Exception as e:
            logger.debug(f"Plugin config resolution warning: {e}")

        # Fallbacks for env variables
        if not zyte_config.get("api_key"):
            api_key = os.getenv("ZYTE_API_KEY")
            if api_key:
                zyte_config["api_key"] = api_key

        self.zyte = ZyteClient(
            api_key=zyte_config.get("api_key"),
            timeout=zyte_config.get("timeout", 30),
            retries=zyte_config.get("retries", 3),
        )

        self.scraper = GitHubScraper(self.zyte)

        weights = analysis_config.get("fit_score_weights", {})
        self.analyzer = RepositoryAnalyzer(weights=weights if weights else None)

        if "cache_ttl_days" not in cache_config and plugin_cfg.get("cache_ttl_days"):
            cache_config["cache_ttl_days"] = plugin_cfg.get("cache_ttl_days")

        cache_ttl_days = (
            cache_config.get("cache_ttl_days")
            or cache_config.get("ttl_days")
            or int(os.getenv("ZYTE_CACHE_TTL_DAYS", "30"))
        )

        # Cache path
        self.cache_db = Path(cache_config.get("db_path", "artifacts/zyte_discovery.db"))
        self.cache_db.parent.mkdir(parents=True, exist_ok=True)
        self.cache = RepositoryCache(
            db_path=str(self.cache_db), cache_ttl_days=int(cache_ttl_days)
        )

        logger.info("RepositoryDiscoveryService initialized")

    async def discover(
        self,
        language: str = "python",
        topics: Optional[List[str]] = None,
        min_stars: int = 0,
        limit: int = 20,
        use_bias: bool = False,
        custom_query: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Discover repositories matching criteria using GitHub Search API.

        Args:
            language: Programming language filter
            topics: List of GitHub topics
            min_stars: Minimum stars
            limit: Maximum results to return

        Returns:
            List of discovered repositories
        """
        topics = topics or []
        logger.info(
            f"Starting repository discovery: lang={language}, topics={topics}, stars>={min_stars}, limit={limit}, bias={use_bias}"
        )

        # Build search query
        if custom_query:
            query = custom_query
        else:
            q_parts = []
            if language:
                q_parts.append(f"language:{language}")
            if min_stars and min_stars > 0:
                q_parts.append(f"stars:>={min_stars}")
            for t in topics:
                q_parts.append(f"topic:{t}")
            if use_bias:
                q_parts.append("automation in:name,description,readme")
            query = "+".join(q_parts)

        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "AAS-Zyte-Discovery",
        }
        # Optional GitHub token for higher rate limits
        gh_token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
        if gh_token:
            headers["Authorization"] = f"Bearer {gh_token}"

        base_url = "https://api.github.com/search/repositories"
        per_page = max(1, min(100, limit))
        pages = max(1, math.ceil(limit / per_page))

        results: List[Dict[str, Any]] = []
        for page in range(1, pages + 1):
            try:
                params = {
                    "q": query,
                    "sort": "stars",
                    "order": "desc",
                    "per_page": per_page,
                    "page": page,
                }
                resp = requests.get(
                    base_url, headers=headers, params=params, timeout=20
                )
                if resp.status_code != 200:
                    logger.warning(
                        f"GitHub search failed: {resp.status_code} {resp.text[:200]}"
                    )
                    break
                data = resp.json()
                items = data.get("items", [])
                remaining = resp.headers.get("X-RateLimit-Remaining")
                logger.debug(
                    f"GitHub search page={page} items={len(items)} remaining={remaining} query='{query}'"
                )
                for it in items:
                    owner = (it.get("owner") or {}).get("login")
                    name = it.get("name")
                    if not owner or not name:
                        continue
                    rec: Dict[str, Any] = {
                        "owner": owner,
                        "name": name,
                        "full_name": it.get("full_name", f"{owner}/{name}"),
                        "url": it.get("html_url"),
                        "description": it.get("description"),
                        "language": it.get("language"),
                        "stargazers_count": it.get("stargazers_count", 0),
                        "license": (it.get("license") or {}).get("spdx_id"),
                        "topics": topics[:] if topics else [],
                    }
                    results.append(rec)
                    if len(results) >= limit:
                        break
                if len(results) >= limit or not items:
                    break
            except Exception as e:
                logger.error(f"GitHub search error: {e}")
                break

        # Optionally enrich top N results with Zyte scraping for metadata/deps
        enriched: List[Dict[str, Any]] = []
        max_enrich = min(10, len(results))
        for rec in results[:max_enrich]:
            try:
                owner = rec["owner"]
                repo = rec["name"]
                meta = await self.scraper.scrape_repo_metadata(owner, repo)
                if meta:
                    rec.update(meta)
                deps = await self.scraper.scrape_dependencies(owner, repo)
                rec["dependencies"] = deps
            except Exception as e:
                logger.debug(f"Enrichment failed for {rec.get('full_name')}: {e}")
            enriched.append(rec)

        logger.info(
            f"Discovery complete: Found {len(results)} repositories (enriched {max_enrich})"
        )
        if not results:
            logger.warning(
                f"GitHub search returned 0 results. Query='{query}' topics={topics} stars>={min_stars} bias={use_bias}"
            )
        return results

    async def analyze_repos(
        self, repos: List[Dict[str, Any]], include_recommendations: bool = True
    ) -> List[AnalysisResult]:
        """Analyze list of repositories.

        Args:
            repos: List of repository metadata dicts
            include_recommendations: Include recommendations in result

        Returns:
            List of AnalysisResult objects
        """
        logger.info(f"Analyzing {len(repos)} repositories")

        results = []
        for repo in repos:
            try:
                result = self.analyzer.analyze(repo)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to analyze {repo.get('full_name')}: {e}")

        logger.info(f"Analysis complete: {len(results)} repositories analyzed")
        return results

    async def export_analysis(
        self,
        results: List[AnalysisResult],
        format_type: str = "json",
        destination: Optional[str] = None,
    ) -> bool:
        """Export analysis results.

        Args:
            results: Analysis results to export
            format_type: Export format (json, csv)
            destination: Output file path or integration name

        Returns:
            True if export successful
        """
        logger.info(f"Exporting {len(results)} analysis results as {format_type}")

        try:
            if format_type == "json":
                data = [
                    {
                        "full_name": r.full_name,
                        "category": r.category.value,
                        "fit_score": r.fit_score,
                        "use_case": r.suggested_use_case,
                        "recommendation": r.integration_recommendation,
                    }
                    for r in results
                ]

                output_path = Path(destination or "artifacts/repo_candidates.json")
                output_path.parent.mkdir(parents=True, exist_ok=True)

                with open(output_path, "w") as f:
                    json.dump(data, f, indent=2)

                logger.info(f"Exported analysis to {output_path}")
                return True
            logger.error(f"Unsupported export format: {format_type}")
            return False

        except Exception as e:
            logger.error(f"Export failed: {e}")
            return False

    async def get_cached_results(
        self, query_filter: Optional[Dict[str, Any]] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Retrieve cached discovery results.

        Args:
            query_filter: Filter criteria
            limit: Maximum results

        Returns:
            List of cached results
        """
        logger.info("Retrieving cached results")
        fit_score_min = 0.0
        category_filter = None
        name_filter = None

        if query_filter:
            fit_score_min = float(
                query_filter.get("fit_score_min")
                or query_filter.get("min_fit_score")
                or 0.0
            )
            category_filter = query_filter.get("category")
            name_filter = (
                query_filter.get("full_name")
                or query_filter.get("full_name_contains")
                or query_filter.get("name_contains")
            )

        cached = self.cache.get_cached_analysis_results(fit_score_min=fit_score_min)
        if category_filter:
            cached = [
                result
                for result in cached
                if getattr(result.category, "value", result.category) == category_filter
            ]
        if name_filter:
            needle = str(name_filter).lower()
            cached = [result for result in cached if needle in result.full_name.lower()]

        serialized: List[Dict[str, Any]] = []
        for result in cached[:limit]:
            item = result.dict()
            if hasattr(result.category, "value"):
                item["category"] = result.category.value
            serialized.append(item)

        return serialized

    async def health_check_zyte(self) -> bool:
        """Check Zyte connectivity.

        Returns:
            True if Zyte is accessible
        """
        is_healthy = await self.zyte.health_check()
        if is_healthy:
            logger.info("Zyte health check passed")
        else:
            logger.error("Zyte health check failed")
        return is_healthy


__all__ = ["RepositoryDiscoveryService"]
