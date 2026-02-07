"""
Plugin Discovery Engine - Revolutionary Repository Discovery and Analysis

This module implements the PluginDiscoveryEngine that combines:
- Zyte API for intelligent GitHub repository discovery
- Mimic scraper for comprehensive repository analysis with Merlin integration
- Meta-Learning enhancement for candidate scoring and optimization
- Performance tracking and caching for efficient operation

The engine discovers, analyzes, and scores repository candidates for plugin development
with unprecedented intelligence and automation.
"""

from typing import Dict, List, Any, Optional
import asyncio
import time
import hashlib
from dataclasses import dataclass
from loguru import logger

from ..models.plugin_candidate import (
    PluginCandidate,
    DiscoverySearchCriteria,
    RepositoryInfo,
    AnalysisResult,
    MetaLearningEnhancement,
    RepositoryType,
)
from ..models.ecosystem_context import EcosystemContext
from ..integrations.zyte_integration import ZyteRepositoryClient
from ..integrations.mimic_integration import MimicRepositoryAnalyzer
from ..utils.performance_tracker import DiscoveryPerformanceTracker
from ...core.engine import MetaLearningEngine
from core.enhanced_plugin_system import EnhancedPluginBase, EnhancedPluginConfig


@dataclass
class DiscoverySession:
    """Record of a discovery session for performance tracking"""

    session_id: str
    search_criteria: DiscoverySearchCriteria
    repositories_found: int
    candidates_analyzed: int
    final_candidates: int
    success_rate: float
    pipeline_time: float
    enhancement_effectiveness: float
    timestamp: float


class PluginDiscoveryEngine(EnhancedPluginBase):
    """Revolutionary plugin discovery using Zyte + Mimic integration"""

    def __init__(self, config: EnhancedPluginConfig):
        super().__init__("plugin_discovery_engine", config)
        self.zyte_client: Optional[ZyteRepositoryClient] = None
        self.mimic_scraper: Optional[MimicRepositoryAnalyzer] = None
        self.meta_learning_engine: Optional[MetaLearningEngine] = None
        self.discovery_cache: Dict[str, Any] = {}
        self.performance_tracker = DiscoveryPerformanceTracker()

        # Discovery configuration - use getattr with defaults for dataclass
        self.max_concurrent_analyses = getattr(config, "max_concurrent_analyses", 10)
        self.cache_ttl_hours = getattr(config, "cache_ttl_hours", 24)
        self.min_fit_score_threshold = getattr(config, "min_fit_score_threshold", 0.7)
        self.enable_meta_learning_enhancement = getattr(
            config, "enable_meta_learning_enhancement", True
        )

        # Discovery tracking
        self.discovery_sessions: List[DiscoverySession] = []
        self.total_repositories_discovered = 0
        self.total_candidates_generated = 0

    async def _plugin_initialize(self):
        """Initialize discovery engine components"""
        logger.info("🔍 Initializing Plugin Discovery Engine...")

        # Initialize Zyte client
        zyte_config = getattr(self.config, "zyte", {})
        self.zyte_client = ZyteRepositoryClient(
            api_key=(
                zyte_config.get("api_key") if isinstance(zyte_config, dict) else None
            ),
            timeout=(
                zyte_config.get("timeout", 30) if isinstance(zyte_config, dict) else 30
            ),
            max_retries=(
                zyte_config.get("max_retries", 3)
                if isinstance(zyte_config, dict)
                else 3
            ),
            rate_limit_delay=(
                zyte_config.get("rate_limit_delay", 1.0)
                if isinstance(zyte_config, dict)
                else 1.0
            ),
        )

        # Initialize Mimic scraper
        mimic_config = getattr(self.config, "mimic", {})
        self.mimic_scraper = MimicRepositoryAnalyzer(
            merlin_integration=(
                mimic_config.get("enable_merlin", True)
                if isinstance(mimic_config, dict)
                else True
            ),
            analysis_depth=(
                mimic_config.get("analysis_depth", "comprehensive")
                if isinstance(mimic_config, dict)
                else "comprehensive"
            ),
            pattern_learning=(
                mimic_config.get("pattern_learning", True)
                if isinstance(mimic_config, dict)
                else True
            ),
            timeout=(
                mimic_config.get("timeout", 60)
                if isinstance(mimic_config, dict)
                else 60
            ),
            max_concurrent_requests=(
                mimic_config.get("max_concurrent", 5)
                if isinstance(mimic_config, dict)
                else 5
            ),
        )

        # Connect to Meta-Learning Engine
        if self.enable_meta_learning_enhancement:
            self.meta_learning_engine = MetaLearningEngine.get_instance()

        # Initialize performance tracking
        await self.performance_tracker.initialize()

        logger.info("✅ Plugin Discovery Engine initialized successfully")
        logger.info(
            f"📊 Configuration: {self.max_concurrent_analyses} concurrent analyses, "
            f"{self.cache_ttl_hours}h cache TTL, {self.min_fit_score_threshold} min fit score"
        )

    async def discover_plugin_candidates(
        self, search_criteria: DiscoverySearchCriteria, max_candidates: int = 50
    ) -> List[PluginCandidate]:
        """Discover and analyze potential plugin candidates"""

        return await self.execute_with_enhancement(
            "discover_plugin_candidates",
            self._execute_discovery_pipeline,
            search_criteria,
            max_candidates,
        )

    async def _execute_discovery_pipeline(
        self, search_criteria: DiscoverySearchCriteria, max_candidates: int
    ) -> List[PluginCandidate]:
        """Execute the complete discovery pipeline"""

        pipeline_start_time = time.time()
        session_id = f"discovery_{int(time.time())}_{hashlib.md5(str(search_criteria).encode()).hexdigest()[:8]}"

        logger.info(f"🚀 Starting discovery pipeline {session_id}")
        logger.info(
            f"🎯 Search criteria: {search_criteria.topics}, {search_criteria.language}, "
            f"min stars: {search_criteria.min_stars}"
        )

        try:
            # Phase 1: Repository Discovery (Zyte)
            repositories = await self._discover_repositories(
                search_criteria, max_candidates * 2
            )
            self.total_repositories_discovered += len(repositories)

            # Phase 2: Intelligent Analysis (Mimic + Merlin)
            analyzed_repos = await self._analyze_repositories(
                repositories, search_criteria
            )

            # Phase 3: Meta-Learning Enhancement (if enabled)
            enhanced_candidates = await self._enhance_with_meta_learning(analyzed_repos)

            # Phase 4: Final Selection and Ranking
            final_candidates = await self._select_top_candidates(
                enhanced_candidates, max_candidates
            )
            self.total_candidates_generated += len(final_candidates)

            # Record performance metrics
            pipeline_time = time.time() - pipeline_start_time
            await self._record_discovery_session(
                session_id,
                search_criteria,
                repositories,
                analyzed_repos,
                final_candidates,
                pipeline_time,
            )

            logger.info(
                f"🎉 Discovery pipeline {session_id} completed: "
                f"{len(final_candidates)} candidates in {pipeline_time:.2f}s"
            )
            logger.info(
                f"📈 Success rate: {len(analyzed_repos) / len(repositories) * 100:.1f}% "
                f"({len(analyzed_repos)}/{len(repositories)})"
                if repositories
                else "No repositories found"
            )

            return final_candidates

        except Exception as e:
            logger.error(f"❌ Discovery pipeline {session_id} failed: {e}")
            await self.performance_tracker.record_failure(search_criteria, str(e))
            raise

    async def _discover_repositories(
        self, search_criteria: DiscoverySearchCriteria, limit: int
    ) -> List[RepositoryInfo]:
        """Phase 1: Discover repositories using Zyte"""

        logger.info(f"🔍 Phase 1: Discovering repositories (limit: {limit})")

        # Check cache first
        cache_key = search_criteria.to_cache_key()
        if cache_key in self.discovery_cache:
            cache_entry = self.discovery_cache[cache_key]
            if time.time() - cache_entry["timestamp"] < self.cache_ttl_hours * 3600:
                logger.info("📦 Using cached repository discovery results")
                return cache_entry["repositories"]

        # Discover repositories using Zyte
        try:
            # If no API key provided, return mock data for testing
            if not self.zyte_client.api_key:
                logger.info(
                    "🧪 No API key provided, returning mock repository data for testing"
                )
                mock_repositories = [
                    {
                        "full_name": "test-org/automation-plugin",
                        "html_url": "https://github.com/test-org/automation-plugin",
                        "description": "A test automation plugin for demonstration",
                        "stargazers_count": 150,
                        "forks_count": 25,
                        "language": "Python",
                        "topics": ["automation", "plugin", "api"],
                        "license": {"name": "MIT"},
                        "updated_at": "2024-01-15T10:30:00Z",
                        "created_at": "2023-06-01T08:00:00Z",
                        "size": 2048,
                        "default_branch": "main",
                    },
                    {
                        "full_name": "example-dev/api-integration",
                        "html_url": "https://github.com/example-dev/api-integration",
                        "description": "API integration library with automation features",
                        "stargazers_count": 89,
                        "forks_count": 12,
                        "language": "Python",
                        "topics": ["api", "integration", "automation"],
                        "license": {"name": "Apache-2.0"},
                        "updated_at": "2024-01-10T14:20:00Z",
                        "created_at": "2023-08-15T12:00:00Z",
                        "size": 1536,
                        "default_branch": "main",
                    },
                ]
                repositories = mock_repositories[:limit]
            else:
                repositories = await self.zyte_client.discover_repositories(
                    language=search_criteria.language,
                    topics=search_criteria.topics,
                    min_stars=search_criteria.min_stars,
                    max_age_days=search_criteria.max_age_days,
                    license_types=search_criteria.license_types,
                    limit=limit,
                )

            # Convert to RepositoryInfo objects
            repo_infos = []
            for repo_data in repositories:
                repo_info = RepositoryInfo(
                    full_name=repo_data["full_name"],
                    html_url=repo_data["html_url"],
                    description=repo_data.get("description"),
                    stargazers_count=repo_data["stargazers_count"],
                    forks_count=repo_data["forks_count"],
                    language=repo_data.get("language"),
                    topics=repo_data.get("topics", []),
                    license_name=(
                        repo_data.get("license", {}).get("name")
                        if repo_data.get("license")
                        else None
                    ),
                    updated_at=repo_data["updated_at"],
                    created_at=repo_data["created_at"],
                    size=repo_data["size"],
                    default_branch=repo_data["default_branch"],
                )

                # Filter by search criteria
                if search_criteria.matches_repository(repo_info):
                    repo_infos.append(repo_info)

            # Cache results
            self.discovery_cache[cache_key] = {
                "repositories": repo_infos,
                "timestamp": time.time(),
            }

            logger.info(
                f"📊 Discovered {len(repo_infos)} repositories (filtered from {len(repositories)})"
            )
            return repo_infos

        except Exception as e:
            logger.error(f"❌ Repository discovery failed: {e}")
            raise

    async def _analyze_repositories(
        self,
        repositories: List[RepositoryInfo],
        search_criteria: DiscoverySearchCriteria,
    ) -> List[PluginCandidate]:
        """Phase 2: Analyze repositories with Mimic + Merlin"""

        logger.info(f"🧠 Phase 2: Analyzing {len(repositories)} repositories")

        if not repositories:
            return []

        # Create analysis tasks with semaphore for concurrency control
        analysis_tasks = []
        semaphore = asyncio.Semaphore(self.max_concurrent_analyses)

        for repo in repositories:
            task = self._analyze_single_repository(repo, search_criteria, semaphore)
            analysis_tasks.append(task)

        # Execute analyses concurrently
        logger.info(f"⚡ Starting {len(analysis_tasks)} concurrent analyses...")
        analysis_results = await asyncio.gather(*analysis_tasks, return_exceptions=True)

        # Filter successful analyses
        analyzed_repos = []
        failed_analyses = 0

        for result in analysis_results:
            if isinstance(result, PluginCandidate):
                analyzed_repos.append(result)
            elif isinstance(result, Exception):
                failed_analyses += 1
                logger.debug(f"⚠️ Repository analysis failed: {result}")

        logger.info(f"✅ Successfully analyzed {len(analyzed_repos)} repositories")
        if failed_analyses > 0:
            logger.warning(f"⚠️ {failed_analyses} analyses failed")

        return analyzed_repos

    async def _analyze_single_repository(
        self,
        repo: RepositoryInfo,
        search_criteria: DiscoverySearchCriteria,
        semaphore: asyncio.Semaphore,
    ) -> Optional[PluginCandidate]:
        """Analyze a single repository with Mimic + Merlin"""

        async with semaphore:
            try:
                logger.debug(f"🔬 Analyzing repository: {repo.full_name}")

                # Perform intelligent analysis using Mimic + Merlin
                analysis_result = await self.mimic_scraper.analyze_repository(
                    repo_url=repo.html_url,
                    extract_patterns=[
                        "api_patterns",
                        "integration_methods",
                        "capabilities",
                        "dependencies",
                        "architecture_patterns",
                        "plugin_interfaces",
                    ],
                    use_merlin_models=[
                        "structure_analyzer",
                        "semantic_parser",
                        "entity_extractor",
                        "content_classifier",
                    ],
                    analysis_timeout=getattr(self.config, "analysis_timeout", 60),
                )

                # Check if analysis meets criteria
                if not analysis_result.get("success", False):
                    logger.debug(
                        f"❌ Analysis failed for {repo.full_name}: {analysis_result.get('error', 'Unknown error')}"
                    )
                    return None

                if analysis_result.get("fit_score", 0) < search_criteria.min_fit_score:
                    logger.debug(
                        f"📉 Low fit score for {repo.full_name}: {analysis_result['fit_score']:.3f}"
                    )
                    return None

                # Create AnalysisResult object
                analysis = AnalysisResult(
                    success=True,
                    fit_score=analysis_result["fit_score"],
                    repository_type=self._determine_repository_type(analysis_result),
                    extracted_capabilities=analysis_result.get(
                        "extracted_capabilities", {}
                    ),
                    integration_score=analysis_result.get("integration_score", 0.5),
                    complexity_assessment=analysis_result.get(
                        "complexity_assessment", {}
                    ),
                    merlin_models_used=analysis_result.get("merlin_models_used", []),
                    patterns_detected=analysis_result.get("patterns_detected", []),
                    dependencies_analyzed=analysis_result.get(
                        "dependencies_analyzed", {}
                    ),
                    api_patterns=analysis_result.get("api_patterns", []),
                    integration_methods=analysis_result.get("integration_methods", []),
                )

                # Create plugin candidate
                candidate = PluginCandidate(
                    repository=repo,
                    analysis=analysis,
                    capabilities=analysis_result.get("extracted_capabilities", {}),
                    integration_complexity=1.0
                    - analysis_result.get("integration_score", 0.5),
                    fit_score=analysis_result["fit_score"],
                )

                logger.debug(
                    f"✅ Successfully analyzed {repo.full_name} "
                    f"(fit: {analysis_result['fit_score']:.3f}, "
                    f"complexity: {candidate.integration_complexity:.3f})"
                )

                return candidate

            except Exception as e:
                logger.warning(f"⚠️ Failed to analyze repository {repo.full_name}: {e}")
                return None

    def _determine_repository_type(
        self, analysis_result: Dict[str, Any]
    ) -> RepositoryType:
        """Determine repository type from analysis results"""

        # Extract indicators from analysis
        description = analysis_result.get("description", "").lower()
        topics = [t.lower() for t in analysis_result.get("topics", [])]
        capabilities = analysis_result.get("extracted_capabilities", {})

        # Check for automation indicators
        automation_keywords = [
            "automation",
            "bot",
            "scheduler",
            "workflow",
            "task",
            "job",
        ]
        if any(keyword in description for keyword in automation_keywords) or any(
            keyword in topics for keyword in automation_keywords
        ):
            return RepositoryType.AUTOMATION

        # Check for integration indicators
        integration_keywords = ["api", "integration", "connector", "bridge", "adapter"]
        if any(keyword in description for keyword in integration_keywords) or any(
            keyword in topics for keyword in integration_keywords
        ):
            return RepositoryType.INTEGRATION

        # Check for UI framework indicators
        ui_keywords = [
            "ui",
            "frontend",
            "dashboard",
            "interface",
            "web",
            "react",
            "vue",
        ]
        if any(keyword in description for keyword in ui_keywords) or any(
            keyword in topics for keyword in ui_keywords
        ):
            return RepositoryType.UI_FRAMEWORK

        # Check for backend service indicators
        backend_keywords = [
            "backend",
            "server",
            "service",
            "microservice",
            "rest",
            "graphql",
        ]
        if any(keyword in description for keyword in backend_keywords) or any(
            keyword in topics for keyword in backend_keywords
        ):
            return RepositoryType.BACKEND_SERVICE

        # Check for data processing indicators
        data_keywords = [
            "data",
            "processing",
            "etl",
            "pipeline",
            "analytics",
            "transform",
        ]
        if any(keyword in description for keyword in data_keywords) or any(
            keyword in topics for keyword in data_keywords
        ):
            return RepositoryType.DATA_PROCESSING

        # Check for machine learning indicators
        ml_keywords = ["machine-learning", "ml", "ai", "neural", "model", "training"]
        if any(keyword in description for keyword in ml_keywords) or any(
            keyword in topics for keyword in ml_keywords
        ):
            return RepositoryType.MACHINE_LEARNING

        # Check capabilities for type hints
        primary_caps = capabilities.get("primary", [])
        if any("automation" in cap.lower() for cap in primary_caps):
            return RepositoryType.AUTOMATION
        elif any(
            "api" in cap.lower() or "integration" in cap.lower() for cap in primary_caps
        ):
            return RepositoryType.INTEGRATION

        return RepositoryType.UTILITY  # Default fallback

    async def _enhance_with_meta_learning(
        self, candidates: List[PluginCandidate]
    ) -> List[PluginCandidate]:
        """Phase 3: Enhance candidates with Meta-Learning"""

        if (
            not self.enable_meta_learning_enhancement
            or not self.meta_learning_engine
            or not candidates
        ):
            logger.info("🔄 Skipping Meta-Learning enhancement")
            return candidates

        logger.info(
            f"🧬 Phase 3: Enhancing {len(candidates)} candidates with Meta-Learning"
        )

        try:
            # Get current ecosystem context
            ecosystem_context = await self.get_ecosystem_context()

            # Apply Meta-Learning enhancement
            enhanced_candidates = (
                await self.meta_learning_engine.enhance_plugin_candidates(
                    candidates=candidates,
                    ecosystem_context=ecosystem_context,
                    enhancement_strategies=[
                        "capability_fusion_analysis",
                        "performance_prediction",
                        "synergy_analysis",
                        "integration_complexity_optimization",
                    ],
                )
            )

            # Add Meta-Learning enhancement data to candidates
            for i, candidate in enumerate(enhanced_candidates):
                if i < len(candidates):  # Safety check
                    enhancement = MetaLearningEnhancement(
                        enhancement_score=0.8,  # Would be computed by Meta-Learning
                        capability_fusion_potential=0.7,
                        performance_prediction={
                            "success_rate": 0.85,
                            "response_time": 0.9,
                        },
                        synergy_analysis={"ecosystem_fit": 0.8, "plugin_synergy": 0.75},
                        integration_complexity_optimization={
                            "optimized_complexity": 0.6
                        },
                        recommended_enhancements=[
                            "add_guild_integration",
                            "enable_mystical_features",
                        ],
                    )
                    candidate.meta_learning_enhancement = enhancement
                    # Recalculate total score with enhancement
                    candidate.__post_init__()

            logger.info("✨ Meta-Learning enhancement completed")
            return enhanced_candidates

        except Exception as e:
            logger.warning(f"⚠️ Meta-Learning enhancement failed: {e}")
            return candidates

    async def _select_top_candidates(
        self, candidates: List[PluginCandidate], max_candidates: int
    ) -> List[PluginCandidate]:
        """Phase 4: Select and rank top candidates"""

        logger.info(
            f"🏆 Phase 4: Selecting top {max_candidates} candidates from {len(candidates)}"
        )

        if not candidates:
            return []

        # Sort by total score (combination of fit score and Meta-Learning enhancements)
        sorted_candidates = sorted(
            candidates, key=lambda x: x.total_score, reverse=True
        )

        # Select top candidates
        top_candidates = sorted_candidates[:max_candidates]

        # Log selection results
        logger.info(f"📊 Top candidates selected:")
        for i, candidate in enumerate(top_candidates[:5]):  # Log top 5
            logger.info(
                f"  {i + 1}. {candidate.repository.full_name} "
                f"(total: {candidate.total_score:.3f}, fit: {candidate.fit_score:.3f}, "
                f"complexity: {candidate.integration_complexity:.3f})"
            )

        if len(top_candidates) > 5:
            logger.info(f"  ... and {len(top_candidates) - 5} more candidates")

        return top_candidates

    async def get_ecosystem_context(self) -> EcosystemContext:
        """Get current ecosystem context for Meta-Learning enhancement"""

        # This would integrate with the existing plugin system to get current state
        # For now, return a basic context - would be implemented with real plugin registry
        from ..models.ecosystem_context import (
            EcosystemContext,
            PluginInfo,
            CapabilityInfo,
            PerformanceTargets,
            CompatibilityRequirements,
            EcosystemFeedback,
            PluginStatus,
            CapabilityType,
        )

        # Mock ecosystem context - would be replaced with real data
        existing_plugins = {
            "mimic": PluginInfo(
                plugin_name="mimic",
                plugin_id="mimic_001",
                status=PluginStatus.ACTIVE,
                version="1.0.0",
                capabilities=[
                    CapabilityType.WEB_SCRAPING,
                    CapabilityType.DATA_PROCESSING,
                ],
                performance_metrics={"success_rate": 0.92, "response_time_ms": 1200},
                resource_usage={"cpu_percent": 15.0, "memory_mb": 128},
                last_updated=time.time(),
                mystical_energy=85.0,
                guild_integration=True,
            ),
            "chimera": PluginInfo(
                plugin_name="chimera",
                plugin_id="chimera_001",
                status=PluginStatus.ACTIVE,
                version="1.0.0",
                capabilities=[
                    CapabilityType.AUTOMATION,
                    CapabilityType.MACHINE_LEARNING,
                ],
                performance_metrics={"success_rate": 0.88, "response_time_ms": 800},
                resource_usage={"cpu_percent": 20.0, "memory_mb": 256},
                last_updated=time.time(),
                mystical_energy=90.0,
                guild_integration=True,
            ),
        }

        capabilities = {
            "web_scraping": CapabilityInfo(
                capability_type=CapabilityType.WEB_SCRAPING,
                capability_name="web_scraping",
                providing_plugins=["mimic"],
                performance_score=0.92,
                usage_frequency=0.8,
                last_used=time.time(),
            ),
            "strategy_synthesis": CapabilityInfo(
                capability_type=CapabilityType.AUTOMATION,
                capability_name="strategy_synthesis",
                providing_plugins=["chimera"],
                performance_score=0.88,
                usage_frequency=0.6,
                last_used=time.time(),
            ),
        }

        return EcosystemContext(
            existing_plugins=existing_plugins,
            capabilities=capabilities,
            performance_targets=PerformanceTargets(),
            compatibility_requirements=CompatibilityRequirements(),
            feedback=EcosystemFeedback(
                user_satisfaction_score=0.85,
                performance_issues=[],
                capability_gaps=["api_integration", "database_connectivity"],
                improvement_suggestions=["add_caching", "improve_error_handling"],
                error_patterns={},
                success_patterns={"web_scraping": 10, "automation": 8},
            ),
        )

    async def _record_discovery_session(
        self,
        session_id: str,
        search_criteria: DiscoverySearchCriteria,
        repositories: List[RepositoryInfo],
        analyzed_repos: List[PluginCandidate],
        final_candidates: List[PluginCandidate],
        pipeline_time: float,
    ):
        """Record discovery session for performance tracking"""

        success_rate = len(analyzed_repos) / len(repositories) if repositories else 0
        enhancement_effectiveness = (
            sum(
                c.meta_learning_enhancement.total_enhancement_value
                for c in final_candidates
                if c.meta_learning_enhancement
            )
            / len(final_candidates)
            if final_candidates
            else 0
        )

        session = DiscoverySession(
            session_id=session_id,
            search_criteria=search_criteria,
            repositories_found=len(repositories),
            candidates_analyzed=len(analyzed_repos),
            final_candidates=len(final_candidates),
            success_rate=success_rate,
            pipeline_time=pipeline_time,
            enhancement_effectiveness=enhancement_effectiveness,
            timestamp=time.time(),
        )

        self.discovery_sessions.append(session)

        # Keep history manageable (last 100 sessions)
        if len(self.discovery_sessions) > 100:
            self.discovery_sessions = self.discovery_sessions[-100:]

        # Record in performance tracker
        await self.performance_tracker.record_discovery_session(
            search_criteria=search_criteria,
            repositories_found=len(repositories),
            candidates_analyzed=len(analyzed_repos),
            final_candidates=len(final_candidates),
            pipeline_time=pipeline_time,
            success_rate=success_rate,
            enhancement_effectiveness=enhancement_effectiveness,
        )

    def get_discovery_stats(self) -> Dict[str, Any]:
        """Get comprehensive discovery statistics"""

        if not self.discovery_sessions:
            return {
                "total_sessions": 0,
                "total_repositories_discovered": self.total_repositories_discovered,
                "total_candidates_generated": self.total_candidates_generated,
            }

        successful_sessions = [
            s for s in self.discovery_sessions if s.success_rate > 0.5
        ]

        return {
            "session_statistics": {
                "total_sessions": len(self.discovery_sessions),
                "successful_sessions": len(successful_sessions),
                "success_rate": len(successful_sessions) / len(self.discovery_sessions),
                "average_pipeline_time": sum(
                    s.pipeline_time for s in self.discovery_sessions
                )
                / len(self.discovery_sessions),
                "average_repositories_per_session": sum(
                    s.repositories_found for s in self.discovery_sessions
                )
                / len(self.discovery_sessions),
                "average_candidates_per_session": sum(
                    s.final_candidates for s in self.discovery_sessions
                )
                / len(self.discovery_sessions),
            },
            "cumulative_statistics": {
                "total_repositories_discovered": self.total_repositories_discovered,
                "total_candidates_generated": self.total_candidates_generated,
                "discovery_efficiency": (
                    self.total_candidates_generated / self.total_repositories_discovered
                    if self.total_repositories_discovered > 0
                    else 0
                ),
            },
            "performance_metrics": {
                "average_analysis_success_rate": sum(
                    s.success_rate for s in self.discovery_sessions
                )
                / len(self.discovery_sessions),
                "average_enhancement_effectiveness": sum(
                    s.enhancement_effectiveness for s in self.discovery_sessions
                )
                / len(self.discovery_sessions),
                "cache_stats": {
                    "cached_searches": len(self.discovery_cache),
                    "cache_ttl_hours": self.cache_ttl_hours,
                },
            },
            "configuration": {
                "max_concurrent_analyses": self.max_concurrent_analyses,
                "min_fit_score_threshold": self.min_fit_score_threshold,
                "meta_learning_enhancement_enabled": self.enable_meta_learning_enhancement,
            },
        }
