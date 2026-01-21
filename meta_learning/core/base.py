"""Base classes for the meta-learning system."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from dataclasses import dataclass
from datetime import datetime
import logging

from .types import Domain, TaskContext, AlgorithmType

if TYPE_CHECKING:
    from ..discovery.types import CapabilityRecommendation


@dataclass
class LearningTask:
    """Represents a learning task to be solved."""
    id: str
    name: str
    description: str
    context: TaskContext
    input_data: Any
    target_output: Optional[Any] = None
    evaluation_metric: str = "accuracy"
    created_at: Optional[datetime] = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()


@dataclass
class TaskAnalysis:
    """Analysis results for a learning task."""
    task_id: str
    complexity_score: float
    recommended_algorithms: List[AlgorithmType]
    estimated_resources: Dict[str, Any]
    success_probability: float
    analysis_timestamp: Optional[datetime] = None
    task_domain: Optional[Domain] = None
    capability_recommendations: Optional[List["CapabilityRecommendation"]] = None
    
    def __post_init__(self):
        if self.analysis_timestamp is None:
            self.analysis_timestamp = datetime.now()


class BaseComponent(ABC):
    """Base class for all meta-learning components."""
    
    def __init__(self, name: str, config: Optional[Dict[str, Any]] = None):
        self.name = name
        self.config = config or {}
        self.logger = logging.getLogger(f"meta_learning.{name}")
        self._initialized = False
        self._performance_history = []
    
    @abstractmethod
    def initialize(self) -> None:
        """Initialize the component."""
        pass
    
    @abstractmethod
    def validate_config(self) -> bool:
        """Validate component configuration."""
        pass
    
    def get_status(self) -> Dict[str, Any]:
        """Get current component status."""
        return {
            "name": self.name,
            "initialized": self._initialized,
            "config": self.config,
            "performance_history_length": len(self._performance_history)
        }
    
    def log_performance(self, metrics: Dict[str, Any]) -> None:
        """Log performance metrics."""
        entry = {
            "timestamp": datetime.now(),
            "metrics": metrics
        }
        self._performance_history.append(entry)
        self.logger.info(f"Performance logged: {metrics}")
    
    def get_performance_history(self) -> List[Dict[str, Any]]:
        """Get performance history."""
        return self._performance_history.copy()
