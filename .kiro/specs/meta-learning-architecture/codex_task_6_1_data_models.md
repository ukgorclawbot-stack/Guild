# Codex Task 6.1a: Create Data Models for Capability Discovery

## TASK OVERVIEW
Create the foundational data models for the Capability Discovery Engine. These models will be used throughout the discovery system for representing emergent behaviors, capabilities, and transfer results.

## FILES TO CREATE
- `meta_learning/discovery/types.py`

## IMPLEMENTATION REQUIREMENTS

### Complete Data Models Implementation

```python
"""
Data models for the Capability Discovery Engine.
Defines all types used for emergent behavior detection and cross-domain transfer.
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Union
from datetime import datetime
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
class DiscoveredCapability:
    """Extended capability with discovery metadata."""
    capability: Capability
    discovery_method: str = ""
    discovery_confidence: float = 0.0
    validation_history: List[Dict[str, Any]] = field(default_factory=list)
    impact_score: float = 0.0
    novelty_score: float = 0.0

@dataclass
class CatalogEntry:
    """Entry in the capability catalog."""
    capability_id: str = ""
    catalog_metadata: Dict[str, Any] = field(default_factory=dict)
    search_keywords: List[str] = field(default_factory=list)
    category_tags: List[str] = field(default_factory=list)
    popularity_score: float = 0.0
    last_accessed: Optional[datetime] = None
    access_count: int = 0

@dataclass
class CapabilityRecommendation:
    """Recommendation of a capability for a specific task."""
    capability_id: str = ""
    task_id: str = ""
    relevance_score: float = 0.0
    confidence: float = 0.0
    reasoning: str = ""
    expected_benefit: float = 0.0
    implementation_complexity: float = 0.0
    recommended_at: datetime = field(default_factory=datetime.now)
```

## VALIDATION REQUIREMENTS
- All dataclasses should have proper default values
- Use UUID generation for unique IDs
- Include comprehensive type hints
- Add proper datetime handling
- Ensure all fields are properly documented

## SUCCESS CRITERIA
- File compiles without errors
- All imports work correctly
- Data models can be instantiated with defaults
- Type hints are comprehensive and accurate
- Code follows existing project patterns

## INTEGRATION NOTES
- These models will be imported by other discovery components
- Follow the same patterns as existing meta_learning types
- Ensure compatibility with JSON serialization for persistence
- Use dataclasses for clean, maintainable code structure