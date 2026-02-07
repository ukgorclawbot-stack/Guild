"""Game automation foundations."""

from .environment import (
    EnvironmentAction,
    EnvironmentEntity,
    EnvironmentModel,
    EnvironmentObservation,
)
from .lifecycle import AgentLifecycle, AgentLifecycleState, LifecycleTransition
from .orchestrator import EpisodeTrace, GameAutomationOrchestrator
from .safety import GuardrailConfig, SafetyGuardrails
from .state_analyzer import GameStateAnalyzer, StateHistory
from .decision_engine import DecisionEngine
from .learning_pipeline import LearningPipeline
from .performance_monitor import PerformanceMonitor
from .model_manager import ModelManager
from .safety_guardian import SafetyGuardian
from .integration_layer import IntegrationLayer
from .game_orchestrator import GameOrchestrator
from .types import (
    Action,
    AudioState,
    Decision,
    GameEvent,
    ModelMetadata,
    PerformanceFeedback,
    StructuredState,
    VisualState,
)
from .strategy_optimizer import (
    ActionType,
    GameAction,
    GameState,
    Objective,
    ObjectiveType,
    ParetoFrontierAnalyzer,
    Strategy,
    StrategyOptimizer,
    StrategyRankingSystem,
)
from .meta_learning import (
    ContextAwareStrategySelector,
    MetaLearningEngine,
    ScenarioContext,
    StrategyExperience,
)
from .telemetry import GameAutomationTelemetry, TelemetrySnapshot

__all__ = [
    "EnvironmentAction",
    "EnvironmentEntity",
    "EnvironmentModel",
    "EnvironmentObservation",
    "AgentLifecycle",
    "AgentLifecycleState",
    "LifecycleTransition",
    "EpisodeTrace",
    "GameAutomationOrchestrator",
    "GuardrailConfig",
    "SafetyGuardrails",
    "GameStateAnalyzer",
    "StateHistory",
    "DecisionEngine",
    "LearningPipeline",
    "PerformanceMonitor",
    "ModelManager",
    "SafetyGuardian",
    "IntegrationLayer",
    "GameOrchestrator",
    "Action",
    "AudioState",
    "Decision",
    "GameEvent",
    "ModelMetadata",
    "PerformanceFeedback",
    "StructuredState",
    "VisualState",
    "ActionType",
    "GameAction",
    "GameState",
    "Objective",
    "ObjectiveType",
    "ParetoFrontierAnalyzer",
    "Strategy",
    "StrategyOptimizer",
    "StrategyRankingSystem",
    "ContextAwareStrategySelector",
    "MetaLearningEngine",
    "ScenarioContext",
    "StrategyExperience",
    "GameAutomationTelemetry",
    "TelemetrySnapshot",
]
