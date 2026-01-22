"""
Zyte Repository Analyzer

Deep repository analysis for plugin potential and integration complexity.
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from loguru import logger

from .integration_utils import IntegrationStatus
from plugins.enhanced_plugin_system import EnhancedPluginBase, EnhancedPluginConfig


@dataclass
class RepositoryAnalysis:
    """Comprehensive repository analysis results"""
    repository_url: str
    repository_name: str
    analysis_timestamp: datetime
    
    # Complexity metrics
    total_files: int
    total_lines_of_code: int
    primary_language: str
    language_breakdown: Dict[str, int]
    
    # Plugin potential
    plugin_potential_score: float  # 0-1
    identified_capabilities: List[str]
    integration_complexity: str  # "low", "medium", "high", "very_high"
    estimated_effort_hours: float
    
    # Compatibility
    compatibility_score: float  # 0-1
    compatibility_issues: List[str]
    required_dependencies: List[str]
    
    # Recommendations
    recommendations: List[str]
    integration_strategy: str
    priority_rating: int  # 1-5
    
    # Additional metadata
    metadata: Dict[str, Any] = field(default_factory=dict)


class ZyteRepositoryAnalyzer(EnhancedPluginBase):
    """Analyze GitHub repositories for plugin potential"""
    
    def __init__(self, config: EnhancedPluginConfig):
        super().__init__("zyte_repository_analyzer", config)
        
        # Configuration
        self.analysis_depth = config.get("analysis_depth", "comprehensive")
        self.min_potential_score = config.get("min_potential_score", 0.5)
        self.max_concurrent_analyses = config.get("max_concurrent_analyses", 3)
        
        # Analysis cache
        self.analysis_cache: Dict[str, RepositoryAnalysis] = {}
        
        logger.info(f"🔍 ZyteRepositoryAnalyzer created: {self.analysis_depth} depth")
    
    async def _plugin_initialize(self):
        """Initialize repository analyzer"""
        logger.info("🚀 Initializing Zyte Repository Analyzer...")
        logger.success("✅ Zyte Repository Analyzer initialized")
    
    async def _plugin_start(self):
        """Start repository analyzer"""
        logger.info("▶️ Starting Zyte Repository Analyzer")
        logger.success("🚀 Zyte Repository Analyzer started")
    
    async def _plugin_stop(self):
        """Stop repository analyzer"""
        logger.info("⏹️ Stopping Zyte Repository Analyzer")
        logger.success("✅ Zyte Repository Analyzer stopped")
    
    async def _execute_guild_task(self, task) -> str:
        """Execute Guild task"""
        return f"Zyte Analyzer: Processed task '{task.title}'"
    
    async def analyze_repository(
        self,
        repository_url: str,
        deep_analysis: bool = True
    ) -> RepositoryAnalysis:
        """Analyze a repository for plugin potential"""
        logger.info(f"🔍 Analyzing repository: {repository_url}")
        
        # Check cache
        if repository_url in self.analysis_cache:
            logger.info(f"📦 Using cached analysis for {repository_url}")
            return self.analysis_cache[repository_url]
        
        # Extract repository name
        repo_name = repository_url.rstrip('/').split('/')[-1]
        
        # Mock analysis - in production would use actual code analysis
        analysis = await self._perform_deep_analysis(repository_url, repo_name)
        
        # Cache result
        self.analysis_cache[repository_url] = analysis
        
        logger.success(
            f"✅ Analysis complete for {repo_name}: "
            f"{analysis.plugin_potential_score:.2f} potential, "
            f"{analysis.integration_complexity} complexity"
        )
        
        return analysis
    
    async def _perform_deep_analysis(
        self,
        repository_url: str,
        repo_name: str
    ) -> RepositoryAnalysis:
        """Perform deep repository analysis"""
        # Mock implementation - would use actual code analysis tools
        
        # Simulate complexity analysis
        total_files = 50
        total_loc = 5000
        primary_language = "python"
        
        # Calculate plugin potential
        potential_score = self._calculate_plugin_potential(
            total_files,
            total_loc,
            primary_language
        )
        
        # Identify capabilities
        capabilities = self._identify_capabilities(repo_name, primary_language)
        
        # Assess integration complexity
        complexity = self._assess_integration_complexity(total_files, total_loc)
        
        # Calculate compatibility
        compatibility_score = self._calculate_compatibility(primary_language)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(
            potential_score,
            complexity,
            compatibility_score
        )
        
        return RepositoryAnalysis(
            repository_url=repository_url,
            repository_name=repo_name,
            analysis_timestamp=datetime.now(),
            total_files=total_files,
            total_lines_of_code=total_loc,
            primary_language=primary_language,
            language_breakdown={primary_language: 90, "javascript": 10},
            plugin_potential_score=potential_score,
            identified_capabilities=capabilities,
            integration_complexity=complexity,
            estimated_effort_hours=self._estimate_effort(total_files, total_loc),
            compatibility_score=compatibility_score,
            compatibility_issues=self._identify_compatibility_issues(primary_language),
            required_dependencies=self._identify_dependencies(primary_language),
            recommendations=recommendations,
            integration_strategy=self._recommend_integration_strategy(potential_score),
            priority_rating=self._calculate_priority_rating(potential_score, complexity),
            metadata={"analysis_depth": self.analysis_depth}
        )
    
    def _calculate_plugin_potential(
        self,
        total_files: int,
        total_loc: int,
        primary_language: str
    ) -> float:
        """Calculate plugin potential score (0-1)"""
        # Mock calculation
        base_score = 0.7
        
        # Adjust for code size
        if total_loc > 1000 and total_loc < 10000:
            base_score += 0.1
        
        # Adjust for language
        if primary_language.lower() in ["python", "javascript", "typescript"]:
            base_score += 0.1
        
        return min(1.0, base_score)
    
    def _identify_capabilities(
        self,
        repo_name: str,
        primary_language: str
    ) -> List[str]:
        """Identify potential plugin capabilities"""
        # Mock implementation
        capabilities = ["data_processing", "api_integration"]
        
        if "ml" in repo_name.lower() or "ai" in repo_name.lower():
            capabilities.append("machine_learning")
        
        if "web" in repo_name.lower():
            capabilities.append("web_scraping")
        
        return capabilities
    
    def _assess_integration_complexity(
        self,
        total_files: int,
        total_loc: int
    ) -> str:
        """Assess integration complexity"""
        if total_loc < 1000:
            return "low"
        elif total_loc < 5000:
            return "medium"
        elif total_loc < 20000:
            return "high"
        else:
            return "very_high"
    
    def _calculate_compatibility(self, primary_language: str) -> float:
        """Calculate AAS compatibility score"""
        # Mock calculation
        if primary_language.lower() == "python":
            return 0.9
        elif primary_language.lower() in ["javascript", "typescript"]:
            return 0.7
        else:
            return 0.5
    
    def _identify_compatibility_issues(self, primary_language: str) -> List[str]:
        """Identify compatibility issues"""
        issues = []
        
        if primary_language.lower() not in ["python", "javascript", "typescript"]:
            issues.append(f"Non-standard language: {primary_language}")
        
        return issues
    
    def _identify_dependencies(self, primary_language: str) -> List[str]:
        """Identify required dependencies"""
        if primary_language.lower() == "python":
            return ["requests", "asyncio", "loguru"]
        else:
            return []
    
    def _generate_recommendations(
        self,
        potential_score: float,
        complexity: str,
        compatibility_score: float
    ) -> List[str]:
        """Generate integration recommendations"""
        recommendations = []
        
        if potential_score > 0.8:
            recommendations.append("High potential - prioritize for integration")
        
        if complexity in ["low", "medium"]:
            recommendations.append("Complexity manageable - good candidate")
        else:
            recommendations.append("High complexity - consider refactoring or wrapper approach")
        
        if compatibility_score > 0.8:
            recommendations.append("Excellent compatibility with AAS ecosystem")
        elif compatibility_score < 0.5:
            recommendations.append("Compatibility concerns - may require significant adaptation")
        
        return recommendations
    
    def _recommend_integration_strategy(self, potential_score: float) -> str:
        """Recommend integration strategy"""
        if potential_score > 0.8:
            return "direct_integration"
        elif potential_score > 0.6:
            return "wrapper_approach"
        else:
            return "selective_extraction"
    
    def _calculate_priority_rating(
        self,
        potential_score: float,
        complexity: str
    ) -> int:
        """Calculate priority rating (1-5, 5 being highest)"""
        base_priority = int(potential_score * 5)
        
        # Adjust for complexity
        if complexity == "low":
            base_priority += 1
        elif complexity == "very_high":
            base_priority -= 1
        
        return max(1, min(5, base_priority))
    
    def _estimate_effort(self, total_files: int, total_loc: int) -> float:
        """Estimate integration effort in hours"""
        # Mock estimation
        base_hours = 10.0
        
        # Scale with code size
        hours = base_hours + (total_loc / 1000) * 5
        
        return min(100.0, hours)
    
    async def analyze_multiple_repositories(
        self,
        repository_urls: List[str],
        deep_analysis: bool = True
    ) -> Dict[str, RepositoryAnalysis]:
        """Analyze multiple repositories concurrently"""
        logger.info(f"🔍 Analyzing {len(repository_urls)} repositories")
        
        import asyncio
        semaphore = asyncio.Semaphore(self.max_concurrent_analyses)
        
        async def analyze_with_semaphore(url: str):
            async with semaphore:
                return await self.analyze_repository(url, deep_analysis)
        
        tasks = {url: analyze_with_semaphore(url) for url in repository_urls}
        results = await asyncio.gather(*tasks.values())
        
        results_dict = dict(zip(tasks.keys(), results))
        
        logger.success(f"✅ Analyzed {len(results_dict)} repositories")
        return results_dict
    
    def get_analysis_stats(self) -> Dict[str, Any]:
        """Get analysis statistics"""
        if not self.analysis_cache:
            return {"total_analyses": 0}
        
        analyses = list(self.analysis_cache.values())
        
        return {
            "total_analyses": len(analyses),
            "average_potential_score": (
                sum(a.plugin_potential_score for a in analyses) / len(analyses)
            ),
            "average_compatibility_score": (
                sum(a.compatibility_score for a in analyses) / len(analyses)
            ),
            "complexity_distribution": self._calculate_complexity_distribution(analyses),
            "high_potential_repos": [
                a.repository_name
                for a in analyses
                if a.plugin_potential_score > 0.8
            ],
            "configuration": {
                "analysis_depth": self.analysis_depth,
                "min_potential_score": self.min_potential_score,
                "max_concurrent_analyses": self.max_concurrent_analyses
            }
        }
    
    def _calculate_complexity_distribution(
        self,
        analyses: List[RepositoryAnalysis]
    ) -> Dict[str, int]:
        """Calculate distribution of integration complexities"""
        distribution = {"low": 0, "medium": 0, "high": 0, "very_high": 0}
        
        for analysis in analyses:
            if analysis.integration_complexity in distribution:
                distribution[analysis.integration_complexity] += 1
        
        return distribution
    
    def get_cached_analysis(self, repository_url: str) -> Optional[RepositoryAnalysis]:
        """Get cached analysis for a repository"""
        return self.analysis_cache.get(repository_url)
    
    def clear_cache(self, repository_url: Optional[str] = None):
        """Clear analysis cache"""
        if repository_url:
            if repository_url in self.analysis_cache:
                del self.analysis_cache[repository_url]
                logger.info(f"🗑️ Cleared cache for {repository_url}")
        else:
            self.analysis_cache.clear()
            logger.info("🗑️ Cleared all analysis cache")
