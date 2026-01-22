"""
Comprehensive test suite for Capability Discovery data models.
Tests instantiation, defaults, serialization, and validation for all types.
"""

import pytest
from datetime import datetime
from meta_learning.discovery.types import (
    # Enums
    CapabilityType,
    BehaviorType,
    ValidationStatus,
    # Core data models
    EmergentBehavior,
    Capability,
    DomainPattern,
    TransferableElement,
    TransferResult,
    EvolutionTrack,
    # Extended models
    DiscoveredCapability,
    CatalogEntry,
    CapabilityRecommendation,
)


# ============================================================================
# Enum Tests
# ============================================================================


def test_capability_type_enum():
    """Test CapabilityType enum values."""
    assert CapabilityType.OPTIMIZATION.value == "optimization"
    assert CapabilityType.PATTERN_RECOGNITION.value == "pattern_recognition"
    assert CapabilityType.ADAPTATION.value == "adaptation"
    assert CapabilityType.SYNTHESIS.value == "synthesis"
    assert CapabilityType.TRANSFER.value == "transfer"
    assert CapabilityType.EMERGENT.value == "emergent"
    assert CapabilityType.HYBRID.value == "hybrid"
    assert len(CapabilityType) == 7


def test_behavior_type_enum():
    """Test BehaviorType enum values."""
    assert BehaviorType.PERFORMANCE_ANOMALY.value == "performance_anomaly"
    assert BehaviorType.NOVEL_PATTERN.value == "novel_pattern"
    assert BehaviorType.UNEXPECTED_SUCCESS.value == "unexpected_success"
    assert BehaviorType.CROSS_DOMAIN_EMERGENCE.value == "cross_domain_emergence"
    assert BehaviorType.SYNTHESIS_INNOVATION.value == "synthesis_innovation"
    assert BehaviorType.ADAPTATION_BREAKTHROUGH.value == "adaptation_breakthrough"
    assert len(BehaviorType) == 6


def test_validation_status_enum():
    """Test ValidationStatus enum values."""
    assert ValidationStatus.PENDING.value == "pending"
    assert ValidationStatus.VALIDATED.value == "validated"
    assert ValidationStatus.FAILED.value == "failed"
    assert ValidationStatus.UNCERTAIN.value == "uncertain"
    assert ValidationStatus.REQUIRES_HUMAN_REVIEW.value == "requires_human_review"
    assert len(ValidationStatus) == 5


# ============================================================================
# EmergentBehavior Tests
# ============================================================================


def test_emergent_behavior_default_instantiation():
    """Test EmergentBehavior can be created with defaults."""
    behavior = EmergentBehavior()
    
    assert behavior.id != ""  # UUID generated
    assert behavior.behavior_type == BehaviorType.PERFORMANCE_ANOMALY
    assert behavior.description == ""
    assert behavior.detection_context == {}
    assert behavior.statistical_significance == 0.0
    assert behavior.confidence_score == 0.0
    assert behavior.source_strategies == []
    assert behavior.performance_delta == 0.0
    assert isinstance(behavior.detected_at, datetime)
    assert behavior.validation_status == ValidationStatus.PENDING
    assert behavior.metadata == {}


def test_emergent_behavior_with_values():
    """Test EmergentBehavior with custom values."""
    behavior = EmergentBehavior(
        behavior_type=BehaviorType.NOVEL_PATTERN,
        description="Discovered novel optimization pattern",
        statistical_significance=3.5,
        confidence_score=0.95,
        source_strategies=["strategy_a", "strategy_b"],
        performance_delta=0.25,
        validation_status=ValidationStatus.VALIDATED,
        metadata={"experiment": "test_001"}
    )
    
    assert behavior.behavior_type == BehaviorType.NOVEL_PATTERN
    assert behavior.description == "Discovered novel optimization pattern"
    assert behavior.statistical_significance == 3.5
    assert behavior.confidence_score == 0.95
    assert len(behavior.source_strategies) == 2
    assert behavior.performance_delta == 0.25
    assert behavior.validation_status == ValidationStatus.VALIDATED
    assert behavior.metadata["experiment"] == "test_001"


def test_emergent_behavior_to_dict():
    """Test EmergentBehavior serialization to dict."""
    behavior = EmergentBehavior(
        description="Test behavior",
        confidence_score=0.9
    )
    
    data = behavior.to_dict()
    
    assert isinstance(data, dict)
    assert "id" in data
    assert data["behavior_type"] == "performance_anomaly"
    assert data["description"] == "Test behavior"
    assert data["confidence_score"] == 0.9
    assert "detected_at" in data
    assert data["validation_status"] == "pending"


def test_emergent_behavior_unique_ids():
    """Test that each EmergentBehavior gets a unique ID."""
    behavior1 = EmergentBehavior()
    behavior2 = EmergentBehavior()
    
    assert behavior1.id != behavior2.id


# ============================================================================
# Capability Tests
# ============================================================================


def test_capability_default_instantiation():
    """Test Capability can be created with defaults."""
    capability = Capability()
    
    assert capability.id != ""
    assert capability.name == ""
    assert capability.capability_type == CapabilityType.EMERGENT
    assert capability.description == ""
    assert capability.source_behaviors == []
    assert capability.performance_characteristics == {}
    assert capability.domain_applicability == []
    assert capability.transferability_score == 0.0
    assert capability.validation_results == []
    assert isinstance(capability.discovered_at, datetime)
    assert capability.last_validated is None
    assert capability.usage_count == 0
    assert capability.success_rate == 0.0
    assert capability.tags == []


def test_capability_with_values():
    """Test Capability with custom values."""
    capability = Capability(
        name="Advanced Optimization",
        capability_type=CapabilityType.OPTIMIZATION,
        description="Meta-optimization capability",
        source_behaviors=["behavior_1", "behavior_2"],
        performance_characteristics={"speed": 0.95, "accuracy": 0.88},
        domain_applicability=["game_ai", "resource_planning"],
        transferability_score=0.85,
        usage_count=10,
        success_rate=0.9,
        tags=["optimization", "meta"]
    )
    
    assert capability.name == "Advanced Optimization"
    assert capability.capability_type == CapabilityType.OPTIMIZATION
    assert capability.description == "Meta-optimization capability"
    assert len(capability.source_behaviors) == 2
    assert capability.performance_characteristics["speed"] == 0.95
    assert len(capability.domain_applicability) == 2
    assert capability.transferability_score == 0.85
    assert capability.usage_count == 10
    assert capability.success_rate == 0.9
    assert "optimization" in capability.tags


def test_capability_to_dict():
    """Test Capability serialization to dict."""
    capability = Capability(
        name="Test Capability",
        usage_count=5,
        success_rate=0.8
    )
    
    data = capability.to_dict()
    
    assert isinstance(data, dict)
    assert data["name"] == "Test Capability"
    assert data["capability_type"] == "emergent"
    assert data["usage_count"] == 5
    assert data["success_rate"] == 0.8
    assert "discovered_at" in data
    assert data["last_validated"] is None


def test_capability_unique_ids():
    """Test that each Capability gets a unique ID."""
    cap1 = Capability()
    cap2 = Capability()
    
    assert cap1.id != cap2.id


# ============================================================================
# DomainPattern Tests
# ============================================================================


def test_domain_pattern_default_instantiation():
    """Test DomainPattern can be created with defaults."""
    pattern = DomainPattern()
    
    assert pattern.id != ""
    assert pattern.domain == ""
    assert pattern.pattern_type == ""
    assert pattern.abstract_representation == {}
    assert pattern.transferability_indicators == []
    assert pattern.success_contexts == []
    assert pattern.extraction_confidence == 0.0
    assert pattern.complexity_score == 0.0
    assert pattern.generalization_potential == 0.0


def test_domain_pattern_with_values():
    """Test DomainPattern with custom values."""
    pattern = DomainPattern(
        domain="game_ai",
        pattern_type="resource_optimization",
        abstract_representation={"type": "graph", "nodes": 10},
        transferability_indicators=["high_generality", "low_coupling"],
        extraction_confidence=0.92,
        complexity_score=0.6,
        generalization_potential=0.85
    )
    
    assert pattern.domain == "game_ai"
    assert pattern.pattern_type == "resource_optimization"
    assert pattern.abstract_representation["nodes"] == 10
    assert len(pattern.transferability_indicators) == 2
    assert pattern.extraction_confidence == 0.92
    assert pattern.complexity_score == 0.6
    assert pattern.generalization_potential == 0.85


# ============================================================================
# TransferableElement Tests
# ============================================================================


def test_transferable_element_default_instantiation():
    """Test TransferableElement can be created with defaults."""
    element = TransferableElement()
    
    assert element.id != ""
    assert element.source_domain == ""
    assert element.target_domain == ""
    assert element.element_type == ""
    assert element.adaptation_requirements == []
    assert element.transfer_confidence == 0.0
    assert element.constraint_compatibility == {}
    assert element.adaptation_complexity == 0.0
    assert element.expected_effectiveness == 0.0


def test_transferable_element_with_values():
    """Test TransferableElement with custom values."""
    element = TransferableElement(
        source_domain="chess",
        target_domain="starcraft",
        element_type="strategic_pattern",
        adaptation_requirements=["real_time_adaptation", "resource_scaling"],
        transfer_confidence=0.75,
        constraint_compatibility={"time": True, "space": False},
        adaptation_complexity=0.65,
        expected_effectiveness=0.8
    )
    
    assert element.source_domain == "chess"
    assert element.target_domain == "starcraft"
    assert element.element_type == "strategic_pattern"
    assert len(element.adaptation_requirements) == 2
    assert element.transfer_confidence == 0.75
    assert element.constraint_compatibility["time"] is True
    assert element.adaptation_complexity == 0.65
    assert element.expected_effectiveness == 0.8


# ============================================================================
# TransferResult Tests
# ============================================================================


def test_transfer_result_default_instantiation():
    """Test TransferResult can be created with defaults."""
    result = TransferResult()
    
    assert result.transfer_id != ""
    assert result.source_strategy_id == ""
    assert result.adapted_strategy_id == ""
    assert result.source_domain == ""
    assert result.target_domain == ""
    assert result.effectiveness_score == 0.0
    assert result.performance_improvement == 0.0
    assert result.adaptation_success is False
    assert result.failure_reasons == []
    assert result.validation_metrics == {}
    assert isinstance(result.transfer_time, datetime)
    assert result.adaptation_effort == 0.0


def test_transfer_result_with_values():
    """Test TransferResult with custom values."""
    result = TransferResult(
        source_strategy_id="strat_001",
        adapted_strategy_id="strat_002",
        source_domain="chess",
        target_domain="poker",
        effectiveness_score=0.82,
        performance_improvement=0.15,
        adaptation_success=True,
        validation_metrics={"win_rate": 0.65, "avg_score": 120.5},
        adaptation_effort=45.2
    )
    
    assert result.source_strategy_id == "strat_001"
    assert result.adapted_strategy_id == "strat_002"
    assert result.source_domain == "chess"
    assert result.target_domain == "poker"
    assert result.effectiveness_score == 0.82
    assert result.performance_improvement == 0.15
    assert result.adaptation_success is True
    assert result.validation_metrics["win_rate"] == 0.65
    assert result.adaptation_effort == 45.2


# ============================================================================
# EvolutionTrack Tests
# ============================================================================


def test_evolution_track_default_instantiation():
    """Test EvolutionTrack can be created with defaults."""
    track = EvolutionTrack()
    
    assert track.capability_id == ""
    assert track.evolution_points == []
    assert track.performance_trajectory == []
    assert track.usage_trajectory == []
    assert track.improvement_rate == 0.0
    assert track.stability_score == 0.0
    assert isinstance(track.last_updated, datetime)


def test_evolution_track_with_values():
    """Test EvolutionTrack with custom values."""
    track = EvolutionTrack(
        capability_id="cap_123",
        evolution_points=[{"time": "2024-01", "score": 0.7}, {"time": "2024-02", "score": 0.8}],
        performance_trajectory=[0.7, 0.75, 0.8, 0.82],
        usage_trajectory=[5, 10, 15, 20],
        improvement_rate=0.15,
        stability_score=0.9
    )
    
    assert track.capability_id == "cap_123"
    assert len(track.evolution_points) == 2
    assert len(track.performance_trajectory) == 4
    assert len(track.usage_trajectory) == 4
    assert track.improvement_rate == 0.15
    assert track.stability_score == 0.9


# ============================================================================
# DiscoveredCapability Tests
# ============================================================================


def test_discovered_capability_default_instantiation():
    """Test DiscoveredCapability can be created with defaults."""
    capability = Capability(name="Test Cap")
    discovered = DiscoveredCapability(capability=capability)
    
    assert discovered.capability == capability
    assert discovered.discovery_method == ""
    assert discovered.discovery_confidence == 0.0
    assert discovered.validation_history == []
    assert discovered.impact_score == 0.0
    assert discovered.novelty_score == 0.0


def test_discovered_capability_with_values():
    """Test DiscoveredCapability with custom values."""
    capability = Capability(name="Advanced Pattern")
    discovered = DiscoveredCapability(
        capability=capability,
        discovery_method="statistical_anomaly_detection",
        discovery_confidence=0.95,
        validation_history=[{"date": "2024-01-15", "result": "passed"}],
        impact_score=0.88,
        novelty_score=0.92
    )
    
    assert discovered.capability.name == "Advanced Pattern"
    assert discovered.discovery_method == "statistical_anomaly_detection"
    assert discovered.discovery_confidence == 0.95
    assert len(discovered.validation_history) == 1
    assert discovered.impact_score == 0.88
    assert discovered.novelty_score == 0.92


# ============================================================================
# CatalogEntry Tests
# ============================================================================


def test_catalog_entry_default_instantiation():
    """Test CatalogEntry can be created with defaults."""
    entry = CatalogEntry()
    
    assert entry.capability_id == ""
    assert entry.catalog_metadata == {}
    assert entry.search_keywords == []
    assert entry.category_tags == []
    assert entry.popularity_score == 0.0
    assert entry.last_accessed is None
    assert entry.access_count == 0


def test_catalog_entry_with_values():
    """Test CatalogEntry with custom values."""
    entry = CatalogEntry(
        capability_id="cap_456",
        catalog_metadata={"version": "1.2", "author": "system"},
        search_keywords=["optimization", "meta", "transfer"],
        category_tags=["advanced", "verified"],
        popularity_score=0.87,
        access_count=42
    )
    
    assert entry.capability_id == "cap_456"
    assert entry.catalog_metadata["version"] == "1.2"
    assert len(entry.search_keywords) == 3
    assert "verified" in entry.category_tags
    assert entry.popularity_score == 0.87
    assert entry.access_count == 42


# ============================================================================
# CapabilityRecommendation Tests
# ============================================================================


def test_capability_recommendation_default_instantiation():
    """Test CapabilityRecommendation can be created with defaults."""
    rec = CapabilityRecommendation()
    
    assert rec.capability_id == ""
    assert rec.task_id == ""
    assert rec.relevance_score == 0.0
    assert rec.confidence == 0.0
    assert rec.reasoning == ""
    assert rec.expected_benefit == 0.0
    assert rec.implementation_complexity == 0.0
    assert isinstance(rec.recommended_at, datetime)


def test_capability_recommendation_with_values():
    """Test CapabilityRecommendation with custom values."""
    rec = CapabilityRecommendation(
        capability_id="cap_789",
        task_id="task_001",
        relevance_score=0.92,
        confidence=0.88,
        reasoning="High domain similarity and proven track record",
        expected_benefit=0.35,
        implementation_complexity=0.4
    )
    
    assert rec.capability_id == "cap_789"
    assert rec.task_id == "task_001"
    assert rec.relevance_score == 0.92
    assert rec.confidence == 0.88
    assert "domain similarity" in rec.reasoning
    assert rec.expected_benefit == 0.35
    assert rec.implementation_complexity == 0.4


# ============================================================================
# Integration Tests
# ============================================================================


def test_all_types_instantiate_with_defaults():
    """Test that all types can be instantiated with default values."""
    types_to_test = [
        EmergentBehavior(),
        Capability(),
        DomainPattern(),
        TransferableElement(),
        TransferResult(),
        EvolutionTrack(),
        CatalogEntry(),
        CapabilityRecommendation(),
    ]
    
    # All should instantiate without errors
    assert len(types_to_test) == 8
    
    # Check ID fields (different field names for different types)
    assert types_to_test[0].id != ""  # EmergentBehavior.id
    assert types_to_test[1].id != ""  # Capability.id
    assert types_to_test[2].id != ""  # DomainPattern.id
    assert types_to_test[3].id != ""  # TransferableElement.id
    assert types_to_test[4].transfer_id != ""  # TransferResult.transfer_id
    # EvolutionTrack uses capability_id (can be empty by default)
    # CatalogEntry uses capability_id (can be empty by default)
    # CapabilityRecommendation doesn't have id field


def test_serialization_roundtrip():
    """Test that key objects can be serialized and maintain data integrity."""
    behavior = EmergentBehavior(
        description="Test behavior",
        confidence_score=0.95,
        source_strategies=["a", "b"]
    )
    
    data = behavior.to_dict()
    
    # Verify all key fields preserved
    assert data["description"] == "Test behavior"
    assert data["confidence_score"] == 0.95
    assert len(data["source_strategies"]) == 2
    
    capability = Capability(
        name="Test Capability",
        usage_count=10,
        tags=["test", "example"]
    )
    
    data = capability.to_dict()
    
    assert data["name"] == "Test Capability"
    assert data["usage_count"] == 10
    assert len(data["tags"]) == 2


def test_enum_compatibility():
    """Test that enums work correctly in data models."""
    behavior = EmergentBehavior(
        behavior_type=BehaviorType.SYNTHESIS_INNOVATION,
        validation_status=ValidationStatus.VALIDATED
    )
    
    assert behavior.behavior_type == BehaviorType.SYNTHESIS_INNOVATION
    assert behavior.validation_status == ValidationStatus.VALIDATED
    
    data = behavior.to_dict()
    assert data["behavior_type"] == "synthesis_innovation"
    assert data["validation_status"] == "validated"
