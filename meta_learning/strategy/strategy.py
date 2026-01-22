"""Learning strategy definitions and data models."""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum

from ..core.types import (
    AlgorithmType,
    Domain,
    ComputationalRequirements,
    MathematicalModel,
)


@dataclass
class PerformanceMetric:
    """Individual performance metric for a strategy."""

    name: str
    value: float
    context: str
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class StrategyElement:
    """Decomposed element of a learning strategy that can be combined."""

    element_id: str
    element_type: str  # "optimizer", "loss_function", "regularizer", etc.
    implementation: str  # Code or algorithm description
    parameters: Dict[str, Any]
    compatibility_tags: List[str]
    performance_impact: float  # Expected impact on performance (-1 to 1)


@dataclass
class StrategyVersion:
    """Version information for a strategy."""

    version: str
    created_at: datetime
    changes: List[str]
    parent_version: Optional[str] = None
    performance_delta: Optional[float] = None


@dataclass
class LearningStrategy:
    """Represents a specific approach to acquiring knowledge or solving problems."""

    id: str
    name: str
    description: str
    algorithm_type: AlgorithmType
    parameters: Dict[str, Any]
    performance_history: List[PerformanceMetric] = field(default_factory=list)
    synthesis_lineage: Optional[List[str]] = None  # Parent strategies if synthesized
    domain_applicability: List[Domain] = field(default_factory=list)
    computational_requirements: Optional[ComputationalRequirements] = None
    mathematical_foundation: Optional[MathematicalModel] = None
    created_timestamp: datetime = field(default_factory=datetime.now)
    last_modified: datetime = field(default_factory=datetime.now)
    version: str = "1.0.0"

    # Strategy implementation
    implementation_code: Optional[str] = None
    implementation_callable: Optional[Any] = None

    # Metadata
    tags: List[str] = field(default_factory=list)
    author: str = "meta_learning_system"
    validation_status: str = "pending"  # pending, validated, failed

    def add_performance_metric(
        self, name: str, value: float, context: str = ""
    ) -> None:
        """Add a performance metric to the strategy."""
        metric = PerformanceMetric(
            name=name, value=value, context=context, timestamp=datetime.now()
        )
        self.performance_history.append(metric)
        self.last_modified = datetime.now()

    def get_latest_performance(self, metric_name: str) -> Optional[PerformanceMetric]:
        """Get the latest performance metric by name."""
        matching_metrics = [
            m for m in self.performance_history if m.name == metric_name
        ]
        if not matching_metrics:
            return None
        return max(matching_metrics, key=lambda m: m.timestamp)

    def get_average_performance(self, metric_name: str) -> Optional[float]:
        """Get average performance for a specific metric."""
        matching_metrics = [
            m for m in self.performance_history if m.name == metric_name
        ]
        if not matching_metrics:
            return None
        return sum(m.value for m in matching_metrics) / len(matching_metrics)

    def is_applicable_to_domain(self, domain: Domain) -> bool:
        """Check if strategy is applicable to a specific domain."""
        return (
            domain in self.domain_applicability
            or Domain.GENERAL in self.domain_applicability
        )

    def meets_computational_requirements(
        self, available_resources: ComputationalRequirements
    ) -> bool:
        """Check if strategy can run with available computational resources."""
        if not self.computational_requirements:
            return True

        req = self.computational_requirements
        return (
            available_resources.cpu_cores >= req.cpu_cores
            and available_resources.memory_mb >= req.memory_mb
            and (not req.gpu_required or available_resources.gpu_required)
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert strategy to dictionary representation."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "algorithm_type": self.algorithm_type.value,
            "parameters": self.parameters,
            "performance_history": [
                {
                    "name": m.name,
                    "value": m.value,
                    "context": m.context,
                    "timestamp": m.timestamp.isoformat(),
                }
                for m in self.performance_history
            ],
            "synthesis_lineage": self.synthesis_lineage,
            "domain_applicability": [d.value for d in self.domain_applicability],
            "created_timestamp": self.created_timestamp.isoformat(),
            "last_modified": self.last_modified.isoformat(),
            "version": self.version,
            "tags": self.tags,
            "author": self.author,
            "validation_status": self.validation_status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LearningStrategy":
        """Create strategy from dictionary representation."""
        # Convert string timestamps back to datetime objects
        created_timestamp = datetime.fromisoformat(data["created_timestamp"])
        last_modified = datetime.fromisoformat(data["last_modified"])

        # Convert performance history
        performance_history = []
        for m_data in data.get("performance_history", []):
            metric = PerformanceMetric(
                name=m_data["name"],
                value=m_data["value"],
                context=m_data["context"],
                timestamp=datetime.fromisoformat(m_data["timestamp"]),
            )
            performance_history.append(metric)

        # Convert enums
        algorithm_type = AlgorithmType(data["algorithm_type"])
        domain_applicability = [Domain(d) for d in data.get("domain_applicability", [])]

        return cls(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            algorithm_type=algorithm_type,
            parameters=data["parameters"],
            performance_history=performance_history,
            synthesis_lineage=data.get("synthesis_lineage"),
            domain_applicability=domain_applicability,
            created_timestamp=created_timestamp,
            last_modified=last_modified,
            version=data["version"],
            tags=data.get("tags", []),
            author=data.get("author", "meta_learning_system"),
            validation_status=data.get("validation_status", "pending"),
        )
