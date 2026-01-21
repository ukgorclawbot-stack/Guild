"""
Meta-Learning Architecture for Recursive Self-Improvement

A revolutionary system that learns how to learn better through recursive optimization,
strategy synthesis, and emergent capability discovery.
"""

__version__ = "0.1.0"
__author__ = "AAS Development Team"

from .core import MetaLearningEngine
from .strategy import LearningStrategy, StrategyRepository

__all__ = [
    "MetaLearningEngine",
    "LearningStrategy",
    "StrategyRepository"
]