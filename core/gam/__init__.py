"""Game Automation Maximization (GAM) package."""

from .types import (
    Action,
    AudioState,
    Decision,
    GameEvent,
    GameState,
    ModelMetadata,
    Objective,
    PerformanceFeedback,
    StructuredState,
    Strategy,
    VisualState,
)
from .state_analyzer import GameStateAnalyzer
from .strategy_optimizer import StrategyOptimizer
from .decision_engine import DecisionEngine
from .learning_pipeline import LearningPipeline
from .safety_guardian import SafetyGuardian
from .integration_layer import IntegrationLayer
from .game_orchestrator import GameOrchestrator
from .performance_monitor import PerformanceMonitor
from .model_manager import ModelManager

__all__ = [
    "Action",
    "AudioState",
    "Decision",
    "GameEvent",
    "GameState",
    "ModelMetadata",
    "Objective",
    "PerformanceFeedback",
    "StructuredState",
    "Strategy",
    "VisualState",
    "GameStateAnalyzer",
    "StrategyOptimizer",
    "DecisionEngine",
    "LearningPipeline",
    "SafetyGuardian",
    "IntegrationLayer",
    "GameOrchestrator",
    "PerformanceMonitor",
    "ModelManager",
]
