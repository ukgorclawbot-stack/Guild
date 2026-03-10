"""
Canonical Subsystem Interface Layer

Consolidates parallel interfaces between core/gam and core/game_automation subsystems.
Provides shared protocol definitions and utility types for:
- Decision engines
- Model managers
- Integration layers
- Learning pipelines
- Game orchestrators
- Strategy optimizers
- Safety guardians
- State analyzers

This module enables both subsystems to work with compatible abstractions while
preserving domain-specific implementations.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union
import time

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


# ============================================================================
# Shared Enums
# ============================================================================


class DecisionPhase(Enum):
    """Phase in decision-making process."""

    EXPLORATION = "exploration"
    ANALYSIS = "analysis"
    EVALUATION = "evaluation"
    SELECTION = "selection"
    EXECUTION = "execution"
    REFLECTION = "reflection"


class GameState(Enum):
    """High-level game/task state."""

    INITIAL = "initial"
    ACTIVE = "active"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    ERROR = "error"


class OptimizationObjective(Enum):
    """Optimization target."""

    REWARD_MAXIMIZATION = "reward_maximization"
    RISK_MINIMIZATION = "risk_minimization"
    TIME_EFFICIENCY = "time_efficiency"
    RESOURCE_EFFICIENCY = "resource_efficiency"
    BALANCED = "balanced"
    CUSTOM = "custom"


class SafetyLevel(Enum):
    """Safety constraint level."""

    UNCONSTRAINED = "unconstrained"
    BASIC = "basic"
    MODERATE = "moderate"
    STRICT = "strict"
    CRITICAL = "critical"


# ============================================================================
# Shared Data Models
# ============================================================================


@dataclass
class GameContext:
    """Shared context describing current game/task state."""

    task_id: str
    state: GameState
    phase: DecisionPhase
    current_step: int = 0
    max_steps: Optional[int] = None
    elapsed_time_s: float = 0.0
    environment_state: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def is_terminal(self) -> bool:
        """Check if in terminal state."""
        return self.state in [GameState.COMPLETED, GameState.FAILED, GameState.ERROR]

    def get_progress_ratio(self) -> float:
        """Get progress ratio if max_steps known."""
        if self.max_steps and self.max_steps > 0:
            return min(1.0, self.current_step / self.max_steps)
        return 0.0


@dataclass
class Decision:
    """Represents a decision made by decision engine."""

    decision_id: str
    phase: DecisionPhase
    action: str
    confidence: float
    rationale: str = ""
    alternatives: List[Tuple[str, float]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def is_high_confidence(self, threshold: float = 0.7) -> bool:
        """Check if confidence exceeds threshold."""
        return self.confidence >= threshold


@dataclass
class StrategyEvaluation:
    """Evaluation result for a strategy/policy."""

    strategy_id: str
    objective: OptimizationObjective
    score: float  # Normalized 0-1
    metrics: Dict[str, float] = field(default_factory=dict)
    constraints_satisfied: bool = True
    feasibility_issues: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def is_optimal(self, threshold: float = 0.9) -> bool:
        """Check if strategy is near-optimal."""
        return self.score >= threshold and self.constraints_satisfied


@dataclass
class ModelUpdateEvent:
    """Event indicating model update/retraining."""

    model_id: str
    event_type: str  # "trained", "updated", "deployed", "reverted"
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metrics: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SafetyViolation:
    """Report of safety constraint violation."""

    violation_id: str
    constraint_name: str
    severity: str  # "warning", "error", "critical"
    message: str
    context: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AnalysisResult:
    """Result from state/environment analysis."""

    analysis_id: str
    component: str  # e.g., "game_state", "player_behavior", "environment"
    findings: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    timestamp: datetime = field(default_factory=datetime.utcnow)


# ============================================================================
# Shared Protocol Interfaces
# ============================================================================


class DecisionEngine(ABC):
    """Protocol for decision-making engine."""

    @abstractmethod
    def initialize(self, context: Dict[str, Any]) -> None:
        """Initialize engine with context."""
        pass

    @abstractmethod
    def decide(self, game_context: GameContext) -> Decision:
        """Make a decision based on current game state."""
        pass

    @abstractmethod
    def get_decision_rationale(self, decision_id: str) -> Dict[str, Any]:
        """Retrieve rationale for a previous decision."""
        pass


class ModelManager(ABC):
    """Protocol for model lifecycle management."""

    @abstractmethod
    def load_model(self, model_id: str, version: Optional[str] = None) -> None:
        """Load a model."""
        pass

    @abstractmethod
    def get_current_model(self) -> Dict[str, Any]:
        """Get currently active model info."""
        pass

    @abstractmethod
    def update_model(self, event: ModelUpdateEvent) -> None:
        """Handle model update event."""
        pass

    @abstractmethod
    def validate_model(self, model_id: str) -> bool:
        """Validate model integrity."""
        pass


class GameOrchestrator(ABC):
    """Protocol for orchestrating game/task execution."""

    @abstractmethod
    def initialize_game(self, task_id: str, config: Dict[str, Any]) -> GameContext:
        """Initialize a new game/task."""
        pass

    @abstractmethod
    def step(self, decision: Decision) -> Tuple[GameContext, Dict[str, Any]]:
        """Execute one step with given decision."""
        pass

    @abstractmethod
    def get_current_context(self) -> GameContext:
        """Get current game context."""
        pass


class StrategyOptimizer(ABC):
    """Protocol for strategy optimization."""

    @abstractmethod
    def evaluate_strategy(self, strategy: Dict[str, Any], context: GameContext) -> StrategyEvaluation:
        """Evaluate a strategy in given context."""
        pass

    @abstractmethod
    def optimize(
        self,
        objective: OptimizationObjective,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Optimize strategy for objective."""
        pass

    @abstractmethod
    def get_pareto_frontier(self) -> List[StrategyEvaluation]:
        """Get Pareto optimal strategies."""
        pass


class SafetyGuardian(ABC):
    """Protocol for safety constraint checking."""

    @abstractmethod
    def check_safety(self, context: GameContext) -> List[SafetyViolation]:
        """Check for safety violations in current context."""
        pass

    @abstractmethod
    def apply_safety_level(self, level: SafetyLevel) -> None:
        """Set safety constraint level."""
        pass

    @abstractmethod
    def get_safety_report(self) -> Dict[str, Any]:
        """Get comprehensive safety report."""
        pass


class StateAnalyzer(ABC):
    """Protocol for state/environment analysis."""

    @abstractmethod
    def analyze(self, context: GameContext) -> AnalysisResult:
        """Analyze current state."""
        pass

    @abstractmethod
    def get_insights(self, component: str) -> Dict[str, Any]:
        """Get insights for specific component."""
        pass

    @abstractmethod
    def predict_next_state(self, context: GameContext, steps_ahead: int = 1) -> List[GameContext]:
        """Predict likely future states."""
        pass


class LearningPipeline(ABC):
    """Protocol for learning and model improvement."""

    @abstractmethod
    def record_experience(self, context: GameContext, decision: Decision, outcome: Dict[str, Any]) -> None:
        """Record learning experience."""
        pass

    @abstractmethod
    def train(self) -> ModelUpdateEvent:
        """Train/update model from recorded experiences."""
        pass

    @abstractmethod
    def get_learning_metrics(self) -> Dict[str, float]:
        """Get metrics on learning progress."""
        pass


class IntegrationLayer(ABC):
    """Protocol for subsystem integration."""

    @abstractmethod
    def register_component(self, name: str, component: Any) -> None:
        """Register a component."""
        pass

    @abstractmethod
    def get_component(self, name: str) -> Optional[Any]:
        """Get a registered component."""
        pass

    @abstractmethod
    def route_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Route message to appropriate component."""
        pass

    @abstractmethod
    def broadcast_event(self, event: Dict[str, Any]) -> None:
        """Broadcast event to all registered components."""
        pass


# ============================================================================
# Composite Subsystem Coordinator
# ============================================================================


@dataclass
class SubsystemCoordinator(LifecycleStateMixin):
    """Coordinates between parallel subsystems."""

    decision_engine: Optional[DecisionEngine] = None
    model_manager: Optional[ModelManager] = None
    game_orchestrator: Optional[GameOrchestrator] = None
    strategy_optimizer: Optional[StrategyOptimizer] = None
    safety_guardian: Optional[SafetyGuardian] = None
    state_analyzer: Optional[StateAnalyzer] = None
    learning_pipeline: Optional[LearningPipeline] = None
    integration_layer: Optional[IntegrationLayer] = None

    def __init__(
        self,
        decision_engine: Optional["DecisionEngine"] = None,
        model_manager: Optional["ModelManager"] = None,
        game_orchestrator: Optional["GameOrchestrator"] = None,
        strategy_optimizer: Optional["StrategyOptimizer"] = None,
        safety_guardian: Optional["SafetyGuardian"] = None,
        state_analyzer: Optional["StateAnalyzer"] = None,
        learning_pipeline: Optional["LearningPipeline"] = None,
        integration_layer: Optional["IntegrationLayer"] = None,
    ) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.decision_engine = decision_engine
        self.model_manager = model_manager
        self.game_orchestrator = game_orchestrator
        self.strategy_optimizer = strategy_optimizer
        self.safety_guardian = safety_guardian
        self.state_analyzer = state_analyzer
        self.learning_pipeline = learning_pipeline
        self.integration_layer = integration_layer
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        registered = sum(
            1 for comp in [
                self.decision_engine, self.model_manager, self.game_orchestrator,
                self.strategy_optimizer, self.safety_guardian, self.state_analyzer,
                self.learning_pipeline, self.integration_layer,
            ] if comp is not None
        )
        payload = (
            StatusPayloadBuilder(service_name="SubsystemCoordinator")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("registered_components", registered)
            .with_metric("fully_configured", self.is_fully_configured())
            .build()
        )
        payload["type"] = "SubsystemCoordinator"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "coordinator_operational": True,
            "lifecycle_running": self.get_lifecycle_state() == LifecycleState.RUNNING,
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"SubsystemCoordinator fully_configured={self.is_fully_configured()}",
            checks=checks,
        )

    def is_fully_configured(self) -> bool:
        """Check if all critical components registered."""
        return (
            self.decision_engine is not None
            and self.model_manager is not None
            and self.game_orchestrator is not None
        )

    def coordinate_step(self, game_context: GameContext) -> Tuple[Decision, Dict[str, Any]]:
        """Coordinate a full step across components."""
        if not self.is_fully_configured():
            raise RuntimeError("Subsystem not fully configured")

        # 1. Analyze state
        analysis = None
        if self.state_analyzer:
            analysis = self.state_analyzer.analyze(game_context)

        # 2. Make decision
        decision = self.decision_engine.decide(game_context)

        # 3. Check safety
        violations = []
        if self.safety_guardian:
            violations = self.safety_guardian.check_safety(game_context)

        # 4. Execute step
        new_context, outcome = self.game_orchestrator.step(decision)

        # 5. Record experience
        if self.learning_pipeline:
            self.learning_pipeline.record_experience(game_context, decision, outcome)

        # 6. Aggregate results
        result = {
            "decision": decision,
            "outcome": outcome,
            "new_context": new_context,
            "violations": violations,
            "analysis": analysis.findings if analysis else None,
        }

        return decision, result

    def evaluate_and_optimize(
        self,
        objective: OptimizationObjective,
        context: GameContext,
    ) -> Optional[StrategyEvaluation]:
        """Evaluate current strategy and suggest optimizations."""
        if not self.strategy_optimizer:
            return None

        current_strategy = getattr(self.game_orchestrator, "get_current_strategy", lambda: {})() if self.game_orchestrator else {}
        return self.strategy_optimizer.evaluate_strategy(current_strategy, context)


# ============================================================================
# Utility Functions
# ============================================================================


def create_game_context(
    task_id: str,
    state: GameState = GameState.INITIAL,
    phase: DecisionPhase = DecisionPhase.EXPLORATION,
    env_state: Optional[Dict[str, Any]] = None,
) -> GameContext:
    """Factory for creating game contexts."""
    return GameContext(
        task_id=task_id,
        state=state,
        phase=phase,
        environment_state=env_state or {},
    )


def create_decision(
    phase: DecisionPhase,
    action: str,
    confidence: float,
    rationale: str = "",
) -> Decision:
    """Factory for creating decisions."""
    from uuid import uuid4

    return Decision(
        decision_id=str(uuid4()),
        phase=phase,
        action=action,
        confidence=confidence,
        rationale=rationale,
    )
