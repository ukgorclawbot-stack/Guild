"""
Data models for the Capability Discovery Engine.
Defines all types used for emergent behavior detection and cross-domain transfer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid


class CapabilityType(Enum):
    """Types of capabilities that can be discovered."""

    OPTIMIZATION = "optimization"
    PATTERN_RECOGNITION = "pattern_recognition"
    ADAPTATION = "adaptation"
    SYNTHESIS = "synthesis"
    TRANSFER = "transfer"
    EMERGENT = "emergent"
    HYBRID = "hybrid"


class BehaviorType(Enum):
    """Types of emergent behaviors that can be detected."""

    PERFORMANCE_ANOMALY = "performance_anomaly"
    NOVEL_PATTERN = "novel_pattern"
    UNEXPECTED_SUCCESS = "unexpected_success"
    CROSS_DOMAIN_EMERGENCE = "cross_domain_emergence"
    SYNTHESIS_INNOVATION = "synthesis_innovation"
    ADAPTATION_BREAKTHROUGH = "adaptation_breakthrough"


class ValidationStatus(Enum):
    """Status of capability validation."""

    PENDING = "pending"
    VALIDATED = "validated"
    FAILED = "failed"
    UNCERTAIN = "uncertain"
    REQUIRES_HUMAN_REVIEW = "requires_human_review"


@dataclass
class EmergentBehavior:
    """Represents an emergent behavior detected during synthesis."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    behavior_type: BehaviorType = BehaviorType.PERFORMANCE_ANOMALY
    description: str = ""
    detection_context: Dict[str, Any] = field(default_factory=dict)
    statistical_significance: float = 0.0  # Z-score or p-value
    confidence_score: float = 0.0  # 0.0 to 1.0
    source_strategies: List[str] = field(default_factory=list)
    performance_delta: float = 0.0  # Performance improvement/change
    detected_at: datetime = field(default_factory=datetime.now)
    validation_status: ValidationStatus = ValidationStatus.PENDING
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "behavior_type": self.behavior_type.value,
            "description": self.description,
            "detection_context": self.detection_context,
            "statistical_significance": self.statistical_significance,
            "confidence_score": self.confidence_score,
            "source_strategies": self.source_strategies,
            "performance_delta": self.performance_delta,
            "detected_at": self.detected_at.isoformat(),
            "validation_status": self.validation_status.value,
            "metadata": self.metadata,
        }


@dataclass
class Capability:
    """Represents a discovered capability."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    capability_type: CapabilityType = CapabilityType.EMERGENT
    description: str = ""
    source_behaviors: List[str] = field(default_factory=list)
    performance_characteristics: Dict[str, float] = field(default_factory=dict)
    domain_applicability: List[str] = field(default_factory=list)
    transferability_score: float = 0.0  # 0.0 to 1.0
    validation_results: List[Dict[str, Any]] = field(default_factory=list)
    discovered_at: datetime = field(default_factory=datetime.now)
    last_validated: Optional[datetime] = None
    usage_count: int = 0
    success_rate: float = 0.0
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "capability_type": self.capability_type.value,
            "description": self.description,
            "source_behaviors": self.source_behaviors,
            "performance_characteristics": self.performance_characteristics,
            "domain_applicability": self.domain_applicability,
            "transferability_score": self.transferability_score,
            "validation_results": self.validation_results,
            "discovered_at": self.discovered_at.isoformat(),
            "last_validated": (
                self.last_validated.isoformat() if self.last_validated else None
            ),
            "usage_count": self.usage_count,
            "success_rate": self.success_rate,
            "tags": self.tags,
        }


@dataclass
class DomainPattern:
    """Represents an abstract pattern extracted from a domain."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    domain: str = ""
    pattern_type: str = ""
    abstract_representation: Dict[str, Any] = field(default_factory=dict)
    transferability_indicators: List[str] = field(default_factory=list)
    success_contexts: List[Dict[str, Any]] = field(default_factory=list)
    extraction_confidence: float = 0.0
    complexity_score: float = 0.0
    generalization_potential: float = 0.0


@dataclass
class TransferableElement:
    """Represents an element that can be transferred between domains."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_domain: str = ""
    target_domain: str = ""
    element_type: str = ""
    adaptation_requirements: List[str] = field(default_factory=list)
    transfer_confidence: float = 0.0
    constraint_compatibility: Dict[str, bool] = field(default_factory=dict)
    adaptation_complexity: float = 0.0
    expected_effectiveness: float = 0.0


@dataclass
class TransferResult:
    """Results of a cross-domain transfer attempt."""

    transfer_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_strategy_id: str = ""
    adapted_strategy_id: str = ""
    source_domain: str = ""
    target_domain: str = ""
    effectiveness_score: float = 0.0
    performance_improvement: float = 0.0
    adaptation_success: bool = False
    failure_reasons: List[str] = field(default_factory=list)
    validation_metrics: Dict[str, float] = field(default_factory=dict)
    transfer_time: datetime = field(default_factory=datetime.now)
    adaptation_effort: float = 0.0  # Computational cost


@dataclass
class EvolutionTrack:
    """Tracks the evolution of a capability over time."""

    capability_id: str = ""
    evolution_points: List[Dict[str, Any]] = field(default_factory=list)
    performance_trajectory: List[float] = field(default_factory=list)
    usage_trajectory: List[int] = field(default_factory=list)
    improvement_rate: float = 0.0
    stability_score: float = 0.0
    last_updated: datetime = field(default_factory=datetime.now)


@dataclass
class AdaptedStrategy:
    """Represents a strategy adapted for a new domain."""

    id: str
    source_strategy_id: str
    target_domain: str
    parameters: Dict[str, Any]
    adaptation_notes: List[str]
    transfer_confidence: float
    constraint_compatibility: Dict[str, bool]
    strategy: Optional[Any] = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class FailurePattern:
    """Aggregated pattern of transfer failures."""

    reason: str
    count: int
    example_transfer_ids: List[str]


@dataclass
class DiscoveredCapability:
    """Extended capability with discovery metadata."""

    capability: Capability
    discovery_method: str = ""
    discovery_confidence: float = 0.0
    validation_history: List[Dict[str, Any]] = field(default_factory=list)
    impact_score: float = 0.0
    novelty_score: float = 0.0
    behaviors: List["EmergentBehavior"] = field(default_factory=list)
    evidence_score: float = 0.0


@dataclass
class CatalogEntry:
    """Entry in the capability catalog."""

    # Primary catalog fields used by the discovery engine
    capability: Optional["Capability"] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    indexed_at: datetime = field(default_factory=datetime.now)
    search_tags: List[str] = field(default_factory=list)

    # Legacy/compatibility fields used by older tests and tooling
    capability_id: str = ""
    catalog_metadata: Dict[str, Any] = field(default_factory=dict)
    search_keywords: List[str] = field(default_factory=list)
    category_tags: List[str] = field(default_factory=list)
    popularity_score: float = 0.0
    last_accessed: Optional[datetime] = None
    access_count: int = 0

    def __post_init__(self) -> None:
        # Keep capability_id in sync with capability if provided.
        if self.capability and not self.capability_id:
            self.capability_id = self.capability.id

        # Mirror metadata fields for compatibility.
        if self.metadata and not self.catalog_metadata:
            self.catalog_metadata = dict(self.metadata)
        elif self.catalog_metadata and not self.metadata:
            self.metadata = dict(self.catalog_metadata)

        # Mirror search tags/keywords.
        if self.search_tags and not self.search_keywords:
            self.search_keywords = list(self.search_tags)
        elif self.search_keywords and not self.search_tags:
            self.search_tags = list(self.search_keywords)


@dataclass
class CapabilityRecommendation:
    """Recommendation of a capability for a specific task."""

    capability_id: str = ""
    # Fields used by the discovery engine
    score: float = 0.0
    reason: str = ""
    matched_domains: List[str] = field(default_factory=list)

    # Legacy/compatibility fields used by tests and other modules
    task_id: str = ""
    relevance_score: float = 0.0
    confidence: float = 0.0
    reasoning: str = ""
    expected_benefit: float = 0.0
    implementation_complexity: float = 0.0
    recommended_at: datetime = field(default_factory=datetime.now)

    def __post_init__(self) -> None:
        # Keep score/relevance_score aligned.
        if self.score == 0.0 and self.relevance_score != 0.0:
            self.score = self.relevance_score
        elif self.relevance_score == 0.0 and self.score != 0.0:
            self.relevance_score = self.score

        # Keep reason/reasoning aligned.
        if not self.reason and self.reasoning:
            self.reason = self.reasoning
        elif not self.reasoning and self.reason:
            self.reasoning = self.reason


@dataclass
class ValidationResult:
    """Validation results for a capability claim."""

    capability_id: str
    validation_score: float
    passed: bool
    metrics: Dict[str, float]
    validated_at: datetime
    notes: List[str] = field(default_factory=list)
