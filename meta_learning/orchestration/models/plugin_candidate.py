"""
Plugin Candidate Data Models

This module defines data models for plugin candidates discovered through the
revolutionary orchestration system.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from enum import Enum
import time
import hashlib


class RepositoryType(Enum):
    """Types of repositories for plugin development"""

    AUTOMATION = "automation"
    INTEGRATION = "integration"
    UI_FRAMEWORK = "ui_framework"
    BACKEND_SERVICE = "backend_service"
    DATA_PROCESSING = "data_processing"
    MACHINE_LEARNING = "machine_learning"
    UTILITY = "utility"
    UNKNOWN = "unknown"


class FitScoreCategory(Enum):
    """Categories for repository fit scores"""

    EXCELLENT = "excellent"  # 0.9+
    GOOD = "good"  # 0.7-0.9
    MODERATE = "moderate"  # 0.5-0.7
    POOR = "poor"  # 0.3-0.5
    UNSUITABLE = "unsuitable"  # <0.3


@dataclass
class RepositoryInfo:
    """Information about a GitHub repository"""

    full_name: str
    html_url: str
    description: Optional[str]
    stargazers_count: int
    forks_count: int
    language: Optional[str]
    topics: List[str]
    license_name: Optional[str]
    updated_at: str
    created_at: str
    size: int
    default_branch: str

    @property
    def domain(self) -> str:
        """Extract domain from repository URL"""
        return self.html_url.split("/")[2] if self.html_url else ""

    @property
    def owner(self) -> str:
        """Extract owner from full name"""
        return self.full_name.split("/")[0] if "/" in self.full_name else ""

    @property
    def name(self) -> str:
        """Extract repository name from full name"""
        return self.full_name.split("/")[1] if "/" in self.full_name else self.full_name


@dataclass
class AnalysisResult:
    """Results from Mimic + Merlin analysis of a repository"""

    success: bool
    fit_score: float
    repository_type: RepositoryType
    extracted_capabilities: Dict[str, List[str]]
    integration_score: float
    complexity_assessment: Dict[str, Any]
    merlin_models_used: List[str]
    patterns_detected: List[str]
    dependencies_analyzed: Dict[str, List[str]]
    api_patterns: List[Dict[str, Any]]
    integration_methods: List[str]
    error_message: Optional[str] = None
    analysis_timestamp: float = field(default_factory=time.time)

    @property
    def fit_category(self) -> FitScoreCategory:
        """Categorize fit score"""
        if self.fit_score >= 0.9:
            return FitScoreCategory.EXCELLENT
        elif self.fit_score >= 0.7:
            return FitScoreCategory.GOOD
        elif self.fit_score >= 0.5:
            return FitScoreCategory.MODERATE
        elif self.fit_score >= 0.3:
            return FitScoreCategory.POOR
        else:
            return FitScoreCategory.UNSUITABLE

    @property
    def primary_capabilities(self) -> List[str]:
        """Get primary capabilities from analysis"""
        return self.extracted_capabilities.get("primary", [])

    @property
    def secondary_capabilities(self) -> List[str]:
        """Get secondary capabilities from analysis"""
        return self.extracted_capabilities.get("secondary", [])


@dataclass
class MetaLearningEnhancement:
    """Meta-Learning enhancements applied to plugin candidate"""

    enhancement_score: float
    capability_fusion_potential: float
    performance_prediction: Dict[str, float]
    synergy_analysis: Dict[str, Any]
    integration_complexity_optimization: Dict[str, Any]
    recommended_enhancements: List[str]
    enhancement_timestamp: float = field(default_factory=time.time)

    @property
    def total_enhancement_value(self) -> float:
        """Calculate total enhancement value"""
        return (
            self.enhancement_score
            + self.capability_fusion_potential
            + sum(self.performance_prediction.values())
            / len(self.performance_prediction)
            if self.performance_prediction
            else 0
        ) / 3


@dataclass
class PluginCandidate:
    """A repository candidate for plugin development"""

    repository: RepositoryInfo
    analysis: AnalysisResult
    capabilities: Dict[str, List[str]]
    integration_complexity: float
    fit_score: float
    discovery_timestamp: float = field(default_factory=time.time)
    meta_learning_enhancement: Optional[MetaLearningEnhancement] = None

    # Computed properties
    candidate_id: str = field(init=False)
    total_score: float = field(init=False)

    def __post_init__(self):
        """Compute derived fields after initialization"""
        # Generate unique candidate ID
        content = f"{self.repository.full_name}_{self.discovery_timestamp}"
        self.candidate_id = hashlib.md5(content.encode()).hexdigest()[:12]

        # Calculate total score including Meta-Learning enhancement
        base_score = (self.fit_score + (1.0 - self.integration_complexity)) / 2
        enhancement_bonus = (
            self.meta_learning_enhancement.total_enhancement_value
            if self.meta_learning_enhancement
            else 0.0
        )
        self.total_score = min(1.0, base_score + enhancement_bonus * 0.2)

    @property
    def is_excellent_candidate(self) -> bool:
        """Check if this is an excellent plugin candidate"""
        return (
            self.total_score >= 0.85
            and self.fit_score >= 0.8
            and self.integration_complexity <= 0.3
        )

    @property
    def primary_language(self) -> str:
        """Get primary programming language"""
        return self.repository.language or "unknown"

    @property
    def estimated_development_time(self) -> str:
        """Estimate development time based on complexity"""
        if self.integration_complexity <= 0.2:
            return "1-2 days"
        elif self.integration_complexity <= 0.4:
            return "3-5 days"
        elif self.integration_complexity <= 0.6:
            return "1-2 weeks"
        elif self.integration_complexity <= 0.8:
            return "2-4 weeks"
        else:
            return "1+ months"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "candidate_id": self.candidate_id,
            "repository": {
                "full_name": self.repository.full_name,
                "html_url": self.repository.html_url,
                "description": self.repository.description,
                "stargazers_count": self.repository.stargazers_count,
                "language": self.repository.language,
                "topics": self.repository.topics,
            },
            "analysis": {
                "success": self.analysis.success,
                "fit_score": self.analysis.fit_score,
                "repository_type": self.analysis.repository_type.value,
                "integration_score": self.analysis.integration_score,
                "fit_category": self.analysis.fit_category.value,
            },
            "scores": {
                "fit_score": self.fit_score,
                "integration_complexity": self.integration_complexity,
                "total_score": self.total_score,
            },
            "capabilities": self.capabilities,
            "metadata": {
                "discovery_timestamp": self.discovery_timestamp,
                "estimated_development_time": self.estimated_development_time,
                "is_excellent_candidate": self.is_excellent_candidate,
            },
        }


@dataclass
class DiscoverySearchCriteria:
    """Search criteria for plugin discovery"""

    topics: List[str] = field(default_factory=lambda: ["automation", "integration"])
    language: str = "python"
    min_stars: int = 50
    max_age_days: int = 365
    license_types: List[str] = field(
        default_factory=lambda: ["mit", "apache-2.0", "bsd-3-clause"]
    )
    min_fit_score: float = 0.7
    repository_types: List[RepositoryType] = field(default_factory=list)
    exclude_patterns: List[str] = field(default_factory=list)

    def to_cache_key(self) -> str:
        """Generate cache key for search criteria"""
        content = (
            f"{'-'.join(sorted(self.topics))}_{self.language}_{self.min_stars}_"
            f"{self.max_age_days}_{'-'.join(sorted(self.license_types))}_"
            f"{self.min_fit_score}"
        )
        return hashlib.md5(content.encode()).hexdigest()[:16]

    def matches_repository(self, repo: RepositoryInfo) -> bool:
        """Check if repository matches search criteria"""
        # Check language
        if self.language != "any" and repo.language != self.language:
            return False

        # Check minimum stars
        if repo.stargazers_count < self.min_stars:
            return False

        # Check topics overlap
        if self.topics and not any(topic in repo.topics for topic in self.topics):
            return False

        # Check license
        if (
            self.license_types
            and repo.license_name
            and repo.license_name.lower() not in [l.lower() for l in self.license_types]
        ):
            return False

        # Check exclude patterns
        for pattern in self.exclude_patterns:
            if (
                pattern.lower() in repo.full_name.lower()
                or pattern.lower() in (repo.description or "").lower()
            ):
                return False

        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "topics": self.topics,
            "language": self.language,
            "min_stars": self.min_stars,
            "max_age_days": self.max_age_days,
            "license_types": self.license_types,
            "min_fit_score": self.min_fit_score,
            "repository_types": [rt.value for rt in self.repository_types],
            "exclude_patterns": self.exclude_patterns,
        }
