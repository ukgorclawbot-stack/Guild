"""Core meta-learning engine and base classes."""

from .engine import MetaLearningEngine
from .base import BaseComponent, LearningTask, TaskAnalysis
from .types import (
    AlgorithmType, 
    Domain, 
    ComputationalRequirements,
    MathematicalModel,
    TaskContext
)

__all__ = [
    "MetaLearningEngine",
    "BaseComponent", 
    "LearningTask",
    "TaskAnalysis",
    "AlgorithmType",
    "Domain",
    "ComputationalRequirements", 
    "MathematicalModel",
    "TaskContext"
]