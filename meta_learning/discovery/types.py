"""Data models for the capability discovery system."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class CapabilityType(Enum):
    """Types of discovered capabilities."""

    OPTIMIZATION = "optimization"
    PATTERN_RECOGNITION = "pattern_recognition"
    ADAPTATION = "adaptation"
    SYNTHESIS = "synthesis"
    TRANSFER = "transfer"
    EMERGENT = "emergent"


class BehaviorType(Enum):
    """Types of emergent behaviors detected during synthesis."""

    PERFORMANCE_ANOMALY = "performance_anomaly"
    NOVEL_PATTERN = "novel_pattern"
    UNEXPECTED_SUCCESS = "unexpected_success"
    CROSS_DOMAIN_EMERGENCE = "cross_domain_emergence"
    SYNTHESIS_INNOVATION = "synthesis_innovation"


@dataclass
class EmergentBehavior:
    """Detected emergent behavior during synthesis."""

    id: str
    behavior_type: BehaviorType
    description: str
    detection_context: Dict[str, Any]
    statistical_significance: float
    confidence_score: float
    source_strategies: List[str]
    performance_delta: float
    detected_at: datetime
    validation_status: str = "pending"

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
            "validation_status": self.validation_status,
        }


@dataclass
class Capability:
    """Represents a discovered capability derived from emergent behaviors."""

    id: str
    name: str
    capability_type: CapabilityType
    description: str
    source_behaviors: List[str]
    performance_characteristics: Dict[str, float]
    domain_applicability: List[str]
    transferability_score: float
    validation_results: List[Dict[str, Any]]
    discovered_at: datetime
    last_validated: Optional[datetime] = None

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
            "last_validated": self.last_validated.isoformat() if self.last_validated else None,
        }


@dataclass
class DomainPattern:
    """Abstract pattern extracted from a domain-specific strategy."""

    id: str
    domain: str
    pattern_type: str
    abstract_representation: Dict[str, Any]
    transferability_indicators: List[str]
    success_contexts: List[Dict[str, Any]]
    extraction_confidence: float


@dataclass
class TransferableElement:
    """Element that can be transferred across domains."""

    id: str
    source_domain: str
    target_domain: str
    element_type: str
    adaptation_requirements: List[str]
    transfer_confidence: float
    constraint_compatibility: Dict[str, bool]


@dataclass
class TransferResult:
    """Result of a cross-domain transfer attempt."""

    transfer_id: str
    source_strategy_id: str
    adapted_strategy_id: str
    effectiveness_score: float
    performance_improvement: float
    adaptation_success: bool
    failure_reasons: List[str]
    validation_metrics: Dict[str, float]


@dataclass
class EvolutionTrack:
    """Tracks the evolution of a capability over time."""

    capability_id: str
    history: List[Dict[str, Any]]
    trend: str
    last_updated: datetime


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
    """Capability along with supporting evidence."""

    capability: Capability
    behaviors: List[EmergentBehavior]
    evidence_score: float


@dataclass
class CatalogEntry:
    """Catalog entry for a discovered capability."""

    capability: Capability
    metadata: Dict[str, Any]
    indexed_at: datetime
    search_tags: List[str]


@dataclass
class CapabilityRecommendation:
    """Recommendation for a capability in a given task context."""

    capability_id: str
    score: float
    reason: str
    matched_domains: List[str]


@dataclass
class ValidationResult:
    """Validation results for a capability claim."""

    capability_id: str
    validation_score: float
    passed: bool
    metrics: Dict[str, float]
    validated_at: datetime
    notes: List[str] = field(default_factory=list)
