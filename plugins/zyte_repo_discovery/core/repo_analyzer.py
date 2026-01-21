"""Repository analysis engine for fit scoring and classification."""

from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from enum import Enum
from loguru import logger


class RepoCategory(str, Enum):
    """Repository category types."""
    AUTOMATION = "automation"
    INTEGRATION = "integration"
    UI_DASHBOARD = "ui_dashboard"
    BACKEND = "backend"
    DATA_PROCESSING = "data_processing"
    LEARNING = "learning"
    UNKNOWN = "unknown"


@dataclass
class AnalysisResult:
    """Repository analysis result."""
    owner: str
    name: str
    full_name: str
    url: str
    category: RepoCategory
    fit_score: float
    code_quality_score: float
    maturity_score: float
    synergy_score: float
    repurpose_cost_score: float
    dependency_score: float
    suggested_use_case: Optional[str] = None
    integration_recommendation: Optional[str] = None
    analysis_metadata: Optional[Dict[str, Any]] = None


class RepositoryAnalyzer:
    """Analyzes repositories for fit and classification."""
    
    def __init__(self, weights: Optional[Dict[str, float]] = None):
        """Initialize analyzer.
        
        Args:
            weights: Weights for fit score calculation
        """
        self.weights = weights or {
            "code_quality": 0.25,
            "maturity": 0.20,
            "synergy": 0.30,
            "repurpose_cost": 0.15,
            "dependencies": 0.10,
        }
    
    def analyze(self, repo_metadata: Dict[str, Any]) -> AnalysisResult:
        """Analyze repository.
        
        Args:
            repo_metadata: Repository metadata from scraper
            
        Returns:
            AnalysisResult with scores and recommendations
        """
        logger.debug(f"Analyzing {repo_metadata.get('full_name')}")
        
        # Classify repo
        category = self._classify_repo(repo_metadata)
        
        # Calculate individual scores
        code_quality = self._score_code_quality(repo_metadata)
        maturity = self._score_maturity(repo_metadata)
        synergy = self._score_synergy(repo_metadata, category)
        repurpose_cost = self._score_repurpose_cost(repo_metadata)
        dependencies = self._score_dependencies(repo_metadata)
        
        # Calculate weighted fit score
        fit_score = (
            code_quality * self.weights["code_quality"] +
            maturity * self.weights["maturity"] +
            synergy * self.weights["synergy"] +
            repurpose_cost * self.weights["repurpose_cost"] +
            dependencies * self.weights["dependencies"]
        )
        
        # Generate recommendations
        use_case = self._suggest_use_case(repo_metadata, category)
        integration = self._suggest_integration(repo_metadata, fit_score)
        
        return AnalysisResult(
            owner=repo_metadata.get("owner"),
            name=repo_metadata.get("name"),
            full_name=repo_metadata.get("full_name"),
            url=repo_metadata.get("url"),
            category=category,
            fit_score=fit_score,
            code_quality_score=code_quality,
            maturity_score=maturity,
            synergy_score=synergy,
            repurpose_cost_score=repurpose_cost,
            dependency_score=dependencies,
            suggested_use_case=use_case,
            integration_recommendation=integration,
            analysis_metadata=repo_metadata
        )
    
    def _classify_repo(self, repo: Dict[str, Any]) -> RepoCategory:
        """Classify repository by use case."""
        description = repo.get("description", "").lower()
        topics = [t.lower() for t in repo.get("topics", [])]
        name = repo.get("name", "").lower()
        
        # Heuristic classification
        keywords = {
            RepoCategory.AUTOMATION: ["automation", "orchestration", "workflow", "task"],
            RepoCategory.INTEGRATION: ["integration", "connector", "adapter", "bridge"],
            RepoCategory.UI_DASHBOARD: ["dashboard", "ui", "frontend", "visualiz"],
            RepoCategory.BACKEND: ["api", "server", "microservice", "backend"],
            RepoCategory.DATA_PROCESSING: ["etl", "pipeline", "data", "analytics"],
            RepoCategory.LEARNING: ["example", "tutorial", "template", "sample"],
        }
        
        combined_text = f"{description} {' '.join(topics)} {name}"
        
        for category, kws in keywords.items():
            if any(kw in combined_text for kw in kws):
                return category
                
        return RepoCategory.UNKNOWN
    
    def _score_code_quality(self, repo: Dict[str, Any]) -> float:
        """Score code quality (0-1)."""
        # Heuristics: stars, description quality, language
        score = 0.5
        
        # Bonus for documented repos
        if repo.get("description") and len(repo["description"]) > 20:
            score += 0.1
            
        # Bonus for recognized languages
        language = repo.get("language", "").lower()
        quality_langs = ["python", "javascript", "typescript", "java", "go", "rust"]
        if language in quality_langs:
            score += 0.2
            
        return min(score, 1.0)
    
    def _score_maturity(self, repo: Dict[str, Any]) -> float:
        """Score project maturity (0-1)."""
        # Heuristics: stars, activity, license
        score = 0.5
        
        # Bonus for license
        if repo.get("license"):
            score += 0.2
            
        # Bonus for topics/topics (indicates organization)
        if repo.get("topics") and len(repo["topics"]) > 0:
            score += 0.1
            
        return min(score, 1.0)
    
    def _score_synergy(self, repo: Dict[str, Any], category: RepoCategory) -> float:
        """Score synergy with AAS (0-1)."""
        score = 0.5
        
        # High synergy categories
        high_synergy_cats = [
            RepoCategory.AUTOMATION,
            RepoCategory.INTEGRATION,
            RepoCategory.BACKEND
        ]
        
        if category in high_synergy_cats:
            score += 0.3
            
        return min(score, 1.0)
    
    def _score_repurpose_cost(self, repo: Dict[str, Any]) -> float:
        """Score repurpose effort (0-1, higher = easier)."""
        score = 0.5
        
        # Python is easiest to repurpose
        if repo.get("language", "").lower() == "python":
            score += 0.2
            
        # Fewer dependencies = easier
        deps = repo.get("dependencies", [])
        if len(deps) <= 5:
            score += 0.1
            
        return min(score, 1.0)
    
    def _score_dependencies(self, repo: Dict[str, Any]) -> float:
        """Score dependency compatibility (0-1)."""
        score = 0.7
        
        # Penalty for many dependencies
        deps = repo.get("dependencies", [])
        if len(deps) > 20:
            score -= 0.2
            
        return max(score, 0.0)
    
    def _suggest_use_case(self, repo: Dict[str, Any], category: RepoCategory) -> str:
        """Suggest use case for repo in AAS context."""
        suggestions = {
            RepoCategory.AUTOMATION: "Create plugin for task orchestration/scheduling",
            RepoCategory.INTEGRATION: "Create plugin for third-party service integration",
            RepoCategory.UI_DASHBOARD: "Create plugin for visualization/monitoring UI",
            RepoCategory.BACKEND: "Create plugin for API/backend service",
            RepoCategory.DATA_PROCESSING: "Create plugin for data pipeline/ETL tasks",
            RepoCategory.LEARNING: "Reference implementation for learning",
            RepoCategory.UNKNOWN: "Requires manual evaluation",
        }
        return suggestions.get(category, "Unknown use case")
    
    def _suggest_integration(self, repo: Dict[str, Any], fit_score: float) -> str:
        """Suggest integration approach."""
        if fit_score >= 0.8:
            return "High fit - Recommend as priority plugin candidate"
        elif fit_score >= 0.6:
            return "Medium fit - Evaluate for adaptation as plugin"
        elif fit_score >= 0.4:
            return "Low fit - Reference only, high adaptation cost"
        else:
            return "Poor fit - Not recommended for integration"


__all__ = ["RepositoryAnalyzer", "AnalysisResult", "RepoCategory"]
