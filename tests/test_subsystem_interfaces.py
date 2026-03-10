"""Test suite for canonical subsystem interfaces."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock

from core.subsystem_interfaces import (
    DecisionPhase,
    GameState,
    OptimizationObjective,
    SafetyLevel,
    GameContext,
    Decision,
    StrategyEvaluation,
    ModelUpdateEvent,
    SafetyViolation,
    AnalysisResult,
    DecisionEngine,
    ModelManager,
    GameOrchestrator,
    StrategyOptimizer,
    SafetyGuardian,
    StateAnalyzer,
    LearningPipeline,
    IntegrationLayer,
    SubsystemCoordinator,
    create_game_context,
    create_decision,
)


def test_decision_phase_enum():
    """DecisionPhase has all phases."""
    assert DecisionPhase.EXPLORATION.value == "exploration"
    assert DecisionPhase.EXECUTION.value == "execution"


def test_game_state_enum():
    """GameState has all states."""
    assert GameState.ACTIVE.value == "active"
    assert GameState.COMPLETED.value == "completed"


def test_optimization_objective_enum():
    """OptimizationObjective has objectives."""
    assert OptimizationObjective.REWARD_MAXIMIZATION.value == "reward_maximization"
    assert OptimizationObjective.BALANCED.value == "balanced"


def test_safety_level_enum():
    """SafetyLevel has levels."""
    assert SafetyLevel.BASIC.value == "basic"
    assert SafetyLevel.CRITICAL.value == "critical"


def test_game_context_creation():
    """GameContext can be created."""
    ctx = GameContext(
        task_id="task1",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EXECUTION,
        current_step=5,
        max_steps=100,
    )
    assert ctx.task_id == "task1"
    assert ctx.current_step == 5


def test_game_context_is_terminal():
    """GameContext.is_terminal() identifies terminal states."""
    active_ctx = GameContext(task_id="t1", state=GameState.ACTIVE, phase=DecisionPhase.EXECUTION)
    assert active_ctx.is_terminal() is False

    completed_ctx = GameContext(task_id="t2", state=GameState.COMPLETED, phase=DecisionPhase.REFLECTION)
    assert completed_ctx.is_terminal() is True

    failed_ctx = GameContext(task_id="t3", state=GameState.FAILED, phase=DecisionPhase.REFLECTION)
    assert failed_ctx.is_terminal() is True


def test_game_context_progress_ratio():
    """GameContext.get_progress_ratio() calculates progress."""
    ctx = GameContext(
        task_id="t1",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EXECUTION,
        current_step=50,
        max_steps=100,
    )
    assert ctx.get_progress_ratio() == 0.5

    # Without max_steps
    ctx2 = GameContext(
        task_id="t2",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EXECUTION,
        current_step=50,
        max_steps=None,
    )
    assert ctx2.get_progress_ratio() == 0.0


def test_decision_creation():
    """Decision can be created."""
    decision = Decision(
        decision_id="d1",
        phase=DecisionPhase.SELECTION,
        action="move_forward",
        confidence=0.85,
        rationale="Best path forward",
    )
    assert decision.action == "move_forward"
    assert decision.confidence == 0.85


def test_decision_is_high_confidence():
    """Decision.is_high_confidence() checks threshold."""
    high_conf = Decision(
        decision_id="d1",
        phase=DecisionPhase.SELECTION,
        action="a1",
        confidence=0.85,
    )
    assert high_conf.is_high_confidence(0.7) is True
    assert high_conf.is_high_confidence(0.9) is False

    low_conf = Decision(
        decision_id="d2",
        phase=DecisionPhase.EXPLORATION,
        action="a2",
        confidence=0.5,
    )
    assert low_conf.is_high_confidence(0.7) is False


def test_strategy_evaluation():
    """StrategyEvaluation tracks strategy performance."""
    eval_result = StrategyEvaluation(
        strategy_id="s1",
        objective=OptimizationObjective.REWARD_MAXIMIZATION,
        score=0.92,
        metrics={"reward": 100, "steps": 50},
        constraints_satisfied=True,
    )
    assert eval_result.score == 0.92
    assert eval_result.constraints_satisfied is True


def test_strategy_evaluation_is_optimal():
    """StrategyEvaluation.is_optimal() checks optimality."""
    optimal = StrategyEvaluation(
        strategy_id="s1",
        objective=OptimizationObjective.BALANCED,
        score=0.95,
        constraints_satisfied=True,
    )
    assert optimal.is_optimal(0.9) is True

    suboptimal = StrategyEvaluation(
        strategy_id="s2",
        objective=OptimizationObjective.BALANCED,
        score=0.75,
        constraints_satisfied=True,
    )
    assert suboptimal.is_optimal(0.9) is False


def test_model_update_event():
    """ModelUpdateEvent tracks model changes."""
    event = ModelUpdateEvent(
        model_id="m1",
        event_type="trained",
        metrics={"accuracy": 0.95, "loss": 0.05},
    )
    assert event.event_type == "trained"
    assert event.metrics["accuracy"] == 0.95


def test_safety_violation():
    """SafetyViolation reports safety issues."""
    violation = SafetyViolation(
        violation_id="v1",
        constraint_name="max_depth",
        severity="error",
        message="Exceeded maximum depth",
    )
    assert violation.severity == "error"
    assert "depth" in violation.message


def test_analysis_result():
    """AnalysisResult stores analysis findings."""
    result = AnalysisResult(
        analysis_id="a1",
        component="game_state",
        findings={"enemies": 3, "health": 80},
        confidence=0.95,
    )
    assert result.component == "game_state"
    assert result.findings["enemies"] == 3


def test_decision_engine_abstract():
    """DecisionEngine is abstract."""
    with pytest.raises(TypeError):
        DecisionEngine()


def test_model_manager_abstract():
    """ModelManager is abstract."""
    with pytest.raises(TypeError):
        ModelManager()


def test_game_orchestrator_abstract():
    """GameOrchestrator is abstract."""
    with pytest.raises(TypeError):
        GameOrchestrator()


def test_strategy_optimizer_abstract():
    """StrategyOptimizer is abstract."""
    with pytest.raises(TypeError):
        StrategyOptimizer()


def test_safety_guardian_abstract():
    """SafetyGuardian is abstract."""
    with pytest.raises(TypeError):
        SafetyGuardian()


def test_state_analyzer_abstract():
    """StateAnalyzer is abstract."""
    with pytest.raises(TypeError):
        StateAnalyzer()


def test_learning_pipeline_abstract():
    """LearningPipeline is abstract."""
    with pytest.raises(TypeError):
        LearningPipeline()


def test_integration_layer_abstract():
    """IntegrationLayer is abstract."""
    with pytest.raises(TypeError):
        IntegrationLayer()


def test_subsystem_coordinator_is_configured():
    """SubsystemCoordinator checks configuration."""
    coordinator = SubsystemCoordinator()
    assert coordinator.is_fully_configured() is False

    # Add mock components
    coordinator.decision_engine = Mock(spec=DecisionEngine)
    coordinator.model_manager = Mock(spec=ModelManager)
    coordinator.game_orchestrator = Mock(spec=GameOrchestrator)

    assert coordinator.is_fully_configured() is True


def test_subsystem_coordinator_coordinate_step():
    """SubsystemCoordinator orchestrates a step."""
    # Create mocks
    decision_engine = Mock(spec=DecisionEngine)
    model_manager = Mock(spec=ModelManager)
    game_orchestrator = Mock(spec=GameOrchestrator)
    learning_pipeline = Mock(spec=LearningPipeline)

    decision = Decision(
        decision_id="d1",
        phase=DecisionPhase.EXECUTION,
        action="forward",
        confidence=0.8,
    )
    decision_engine.decide.return_value = decision

    new_context = GameContext(
        task_id="t1",
        state=GameState.IN_PROGRESS,
        phase=DecisionPhase.EXECUTION,
    )
    outcome = {"reward": 10, "step_count": 1}
    game_orchestrator.step.return_value = (new_context, outcome)

    coordinator = SubsystemCoordinator(
        decision_engine=decision_engine,
        model_manager=model_manager,
        game_orchestrator=game_orchestrator,
        learning_pipeline=learning_pipeline,
    )

    game_context = GameContext(
        task_id="t1",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EXECUTION,
    )

    returned_decision, result = coordinator.coordinate_step(game_context)

    assert returned_decision.action == "forward"
    assert result["outcome"]["reward"] == 10
    assert learning_pipeline.record_experience.called


def test_subsystem_coordinator_not_configured_error():
    """SubsystemCoordinator raises error if not configured."""
    coordinator = SubsystemCoordinator()

    game_context = GameContext(
        task_id="t1",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EXECUTION,
    )

    with pytest.raises(RuntimeError, match="not fully configured"):
        coordinator.coordinate_step(game_context)


def test_subsystem_coordinator_evaluate_and_optimize():
    """SubsystemCoordinator evaluates and optimizes."""
    strategy_optimizer = Mock(spec=StrategyOptimizer)
    game_orchestrator = MagicMock(spec=GameOrchestrator)
    game_orchestrator.get_current_strategy = MagicMock(return_value={})

    eval_result = StrategyEvaluation(
        strategy_id="s1",
        objective=OptimizationObjective.REWARD_MAXIMIZATION,
        score=0.85,
    )
    strategy_optimizer.evaluate_strategy.return_value = eval_result

    coordinator = SubsystemCoordinator(
        strategy_optimizer=strategy_optimizer,
        game_orchestrator=game_orchestrator,
    )

    game_context = GameContext(
        task_id="t1",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EVALUATION,
    )

    result = coordinator.evaluate_and_optimize(
        OptimizationObjective.REWARD_MAXIMIZATION,
        game_context,
    )

    assert result.score == 0.85


def test_create_game_context_factory():
    """create_game_context factory creates context."""
    ctx = create_game_context("task1", env_state={"level": 1})
    assert ctx.task_id == "task1"
    assert ctx.state == GameState.INITIAL
    assert ctx.environment_state["level"] == 1


def test_create_decision_factory():
    """create_decision factory creates decision."""
    decision = create_decision(
        phase=DecisionPhase.SELECTION,
        action="test_action",
        confidence=0.88,
        rationale="test rationale",
    )
    assert decision.action == "test_action"
    assert decision.confidence == 0.88
    assert decision.phase == DecisionPhase.SELECTION
