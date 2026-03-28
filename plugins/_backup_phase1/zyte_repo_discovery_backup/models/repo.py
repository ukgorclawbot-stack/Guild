"""Data models for repository discovery and analysis caching."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class RepoCategory(str, Enum):
    """Repository category classification."""

    AUTOMATION = "automation"
    INTEGRATION = "integration"
    UI_DASHBOARD = "ui_dashboard"
    BACKEND = "backend"
    DATA_PROCESSING = "data_processing"
    LEARNING = "learning"
    UNKNOWN = "unknown"


class Language(str, Enum):
    """Programming language classification."""

    PYTHON = "python"
    JAVASCRIPT = "javascript"
    CSHARP = "csharp"
    GO = "go"
    RUST = "rust"
    JAVA = "java"
    TYPESCRIPT = "typescript"
    OTHER = "other"


class Repository(BaseModel):
    """GitHub repository metadata."""

    owner: str = Field(..., description="Repository owner")
    name: str = Field(..., description="Repository name")
    url: str = Field(..., description="Repository URL")
    full_name: str = Field(..., description="Full repository name (owner/name)")

    description: Optional[str] = Field(None, description="Repository description")
    language: Optional[Language] = Field(
        None, description="Primary programming language"
    )
    languages: Dict[str, int] = Field(
        default_factory=dict, description="All languages by byte count"
    )

    topics: List[str] = Field(
        default_factory=list, description="Repository topics/tags"
    )
    license: Optional[str] = Field(None, description="License type")

    stars: int = Field(default=0, description="Star count")
    forks: int = Field(default=0, description="Fork count")
    watchers: int = Field(default=0, description="Watcher count")

    dependencies: List[str] = Field(
        default_factory=list, description="Direct dependencies"
    )
    dependency_count: int = Field(default=0, description="Total dependency count")

    created_at: Optional[datetime] = Field(None, description="Repository creation date")
    updated_at: Optional[datetime] = Field(None, description="Last update date")
    pushed_at: Optional[datetime] = Field(None, description="Last push date")

    has_documentation: bool = Field(default=False, description="Has comprehensive docs")
    has_tests: bool = Field(default=False, description="Has test suite")
    has_ci: bool = Field(default=False, description="Has CI/CD configured")

    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional metadata"
    )


class AnalysisResult(BaseModel):
    """Repository analysis and fit scoring result."""

    # Repository reference
    full_name: str = Field(..., description="Repository full name")
    repository_url: str = Field(..., description="Repository URL")

    # Classification
    category: RepoCategory = Field(..., description="Category classification")

    # Scoring breakdown (0-1 scale)
    code_quality_score: float = Field(
        ..., ge=0, le=1, description="Code quality heuristic (0-1)"
    )
    maturity_score: float = Field(
        ..., ge=0, le=1, description="Maturity indicator (0-1)"
    )
    synergy_score: float = Field(..., ge=0, le=1, description="AAS synergy fit (0-1)")
    repurpose_cost_score: float = Field(
        ..., ge=0, le=1, description="Repurposing cost (0-1)"
    )
    dependency_score: float = Field(
        ..., ge=0, le=1, description="Dependency health (0-1)"
    )

    # Aggregated fit score
    fit_score: float = Field(..., ge=0, le=1, description="Weighted fit score (0-1)")
    confidence: float = Field(
        default=0.7, ge=0, le=1, description="Confidence in analysis"
    )

    # Recommendations
    suggested_use_case: str = Field(..., description="Primary use case suggestion")
    integration_recommendation: str = Field(
        ..., description="Integration recommendation"
    )
    risk_factors: List[str] = Field(
        default_factory=list, description="Identified risks"
    )
    opportunities: List[str] = Field(
        default_factory=list, description="Opportunities for AAS"
    )

    # Metadata
    analysis_timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Analysis time"
    )
    plugin_version: str = Field(default="1.0.0", description="Plugin version used")
    notes: Optional[str] = Field(None, description="Analysis notes")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            RepoCategory: lambda v: v.value,
        }


class DiscoveryFilter(BaseModel):
    """Filters for repository discovery."""

    language: Optional[str] = Field(None, description="Filter by language")
    topics: Optional[List[str]] = Field(None, description="Filter by topics (OR query)")
    min_stars: int = Field(default=1, description="Minimum star count")
    max_stars: Optional[int] = Field(None, description="Maximum star count")
    exclude_forks: bool = Field(default=True, description="Exclude forked repositories")
    exclude_archived: bool = Field(
        default=True, description="Exclude archived repositories"
    )
    created_after: Optional[datetime] = Field(None, description="Created after date")
    has_documentation: Optional[bool] = Field(None, description="Has README/docs")
    has_tests: Optional[bool] = Field(None, description="Has test suite")
    has_ci: Optional[bool] = Field(None, description="Has CI configured")


class DiscoveryCriteria(BaseModel):
    """Advanced discovery criteria with weighting."""

    query: str = Field(..., description="Search query")
    filters: DiscoveryFilter = Field(default_factory=DiscoveryFilter)
    limit: int = Field(default=50, description="Max results")
    sort_by: str = Field(
        default="stars", description="Sort by: stars, updated, created"
    )
    sort_order: str = Field(default="desc", description="Sort order: asc or desc")
