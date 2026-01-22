"""
Integration Utilities

Shared utilities, enums, and data classes for the Enhanced Plugin Integration Layer.
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from datetime import datetime


class IntegrationStatus(Enum):
    """Status of an integration operation"""
    PENDING = auto()
    IN_PROGRESS = auto()
    COMPLETED = auto()
    FAILED = auto()
    ROLLED_BACK = auto()


class EnhancementType(Enum):
    """Type of plugin enhancement"""
    WEB_INTELLIGENCE = auto()
    STRATEGY_EVOLUTION = auto()
    CAPABILITY_FUSION = auto()
    PERFORMANCE_OPTIMIZATION = auto()
    PATTERN_LEARNING = auto()


class IntelligenceLevel(Enum):
    """Level of intelligence for web scraping"""
    BASIC = "basic"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


@dataclass
class WebSource:
    """Configuration for a web data source"""
    url: str
    pattern_types: List[str] = field(default_factory=list)
    update_frequency: str = "daily"
    priority: int = 1
    quality_threshold: float = 0.8
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PerformanceMetrics:
    """Performance metrics for plugin or strategy"""
    success_rate: float
    avg_response_time: float
    resource_usage: Dict[str, float]
    error_count: int
    total_executions: int
    last_execution: Optional[datetime] = None
    improvement_rate: float = 0.0
    
    def get_overall_score(self) -> float:
        """Calculate overall performance score (0-1)"""
        # Weighted combination of metrics
        score = (
            self.success_rate * 0.4 +
            (1.0 - min(self.avg_response_time / 10.0, 1.0)) * 0.3 +
            (1.0 - min(self.resource_usage.get("memory", 0) / 100.0, 1.0)) * 0.2 +
            (1.0 - min(self.error_count / self.total_executions, 1.0)) * 0.1
        )
        return max(0.0, min(1.0, score))


@dataclass
class ValidationResult:
    """Result of strategy or enhancement validation"""
    is_valid: bool
    confidence: float
    predicted_improvement: float
    risks: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    validation_time: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class IntegrationMetadata:
    """Metadata for integration operations"""
    integration_id: str
    plugin_id: str
    enhancement_type: EnhancementType
    status: IntegrationStatus
    created_at: datetime
    completed_at: Optional[datetime] = None
    performance_before: Optional[PerformanceMetrics] = None
    performance_after: Optional[PerformanceMetrics] = None
    error_message: Optional[str] = None
    rollback_available: bool = True


def extract_domain(url: str) -> str:
    """Extract domain from URL"""
    from urllib.parse import urlparse
    parsed = urlparse(url)
    return parsed.netloc or parsed.path.split('/')[0]


def calculate_improvement(before: PerformanceMetrics, after: PerformanceMetrics) -> float:
    """Calculate performance improvement percentage"""
    before_score = before.get_overall_score()
    after_score = after.get_overall_score()
    
    if before_score == 0:
        return 0.0
    
    return (after_score - before_score) / before_score


def format_duration(seconds: float) -> str:
    """Format duration in human-readable format"""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        return f"{seconds / 60:.1f}m"
    else:
        return f"{seconds / 3600:.1f}h"


def merge_patterns(pattern_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge multiple extraction patterns"""
    merged = {
        "selectors": [],
        "attributes": [],
        "validators": [],
        "confidence": 0.0
    }
    
    for pattern in pattern_list:
        if "selectors" in pattern:
            merged["selectors"].extend(pattern["selectors"])
        if "attributes" in pattern:
            merged["attributes"].extend(pattern["attributes"])
        if "validators" in pattern:
            merged["validators"].extend(pattern["validators"])
        if "confidence" in pattern:
            merged["confidence"] += pattern["confidence"]
    
    # Average confidence
    if pattern_list:
        merged["confidence"] /= len(pattern_list)
    
    # Remove duplicates
    merged["selectors"] = list(set(merged["selectors"]))
    merged["attributes"] = list(set(merged["attributes"]))
    
    return merged
