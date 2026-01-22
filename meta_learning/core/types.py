"""Type definitions for the meta-learning system."""

from enum import Enum
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta


class AlgorithmType(Enum):
    """Types of learning algorithms."""

    SUPERVISED = "supervised"
    UNSUPERVISED = "unsupervised"
    REINFORCEMENT = "reinforcement"
    META_LEARNING = "meta_learning"
    HYBRID = "hybrid"
    SYNTHESIZED = "synthesized"
    OPTIMIZATION = "optimization"


class Domain(Enum):
    """Problem domains for learning tasks."""

    CLASSIFICATION = "classification"
    REGRESSION = "regression"
    OPTIMIZATION = "optimization"
    PLANNING = "planning"
    REASONING = "reasoning"
    NATURAL_LANGUAGE = "natural_language"
    COMPUTER_VISION = "computer_vision"
    ROBOTICS = "robotics"
    GAME_PLAYING = "game_playing"
    GENERAL = "general"


@dataclass
class ComputationalRequirements:
    """Computational resource requirements for a strategy."""

    cpu_cores: int
    memory_mb: int
    gpu_required: bool = False
    max_execution_time: Optional[timedelta] = None
    parallel_capable: bool = False


@dataclass
class MathematicalModel:
    """Mathematical foundation of a learning strategy."""

    model_type: str
    parameters: Dict[str, Any]
    constraints: List[str]
    assumptions: List[str]
    theoretical_guarantees: List[str]


@dataclass
class TaskContext:
    """Context information for a learning task."""

    domain: Domain
    complexity_level: int  # 1-10 scale
    data_size: int
    feature_dimensions: int
    noise_level: float
    time_constraints: Optional[timedelta]
    accuracy_requirements: float
    resource_constraints: ComputationalRequirements
