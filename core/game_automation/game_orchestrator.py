"""Top-level GAM orchestrator for game automation."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .decision_engine import DecisionEngine
from .integration_layer import IntegrationLayer
from .learning_pipeline import LearningPipeline
from .model_manager import ModelManager
from .performance_monitor import PerformanceMonitor
from .safety_guardian import SafetyGuardian
from .state_analyzer import GameStateAnalyzer
from .strategy_optimizer import StrategyOptimizer
from .types import Action, GameState, Objective, PerformanceFeedback


class GameOrchestrator:
    """Coordinates GAM components for a single decision cycle."""

    def __init__(
        self,
        analyzer: Optional[GameStateAnalyzer] = None,
        optimizer: Optional[StrategyOptimizer] = None,
        decision_engine: Optional[DecisionEngine] = None,
        learning_pipeline: Optional[LearningPipeline] = None,
        performance_monitor: Optional[PerformanceMonitor] = None,
        model_manager: Optional[ModelManager] = None,
        safety_guardian: Optional[SafetyGuardian] = None,
        integration_layer: Optional[IntegrationLayer] = None,
    ) -> None:
        self.analyzer = analyzer or GameStateAnalyzer()
        self.optimizer = optimizer or StrategyOptimizer()
        self.decision_engine = decision_engine or DecisionEngine()
        self.learning_pipeline = learning_pipeline or LearningPipeline()
        self.performance_monitor = performance_monitor or PerformanceMonitor()
        self.model_manager = model_manager or ModelManager()
        self.safety_guardian = safety_guardian or SafetyGuardian()
        self.integration = integration_layer or IntegrationLayer()

    def run_cycle(
        self,
        visual_input: Dict[str, Any],
        audio_input: Optional[Dict[str, Any]] = None,
        structured_input: Optional[Dict[str, Any]] = None,
        objectives: Optional[List[Objective]] = None,
        available_actions: Optional[List[Action]] = None,
    ) -> Dict[str, Any]:
        state = self.analyzer.fuse_multi_modal_state(
            {
                "visual": visual_input,
                "audio": audio_input,
                "structured": structured_input,
            }
        )
        strategies = self.optimizer.generate_strategies_sync(
            state, objectives or []
        )
        chosen = self.optimizer.select_best_strategy(strategies)
        if available_actions:
            actions = available_actions
        elif chosen.actions:
            actions = [
                Action(
                    action_type=(
                        action.action_type.value
                        if hasattr(action.action_type, "value")
                        else str(action.action_type)
                    ),
                    parameters=getattr(action, "parameters", {}),
                )
                for action in chosen.actions
            ]
        else:
            actions = [Action(action_type="noop")]
        decision = self.decision_engine.make_decision(state, actions)

        safety = self.safety_guardian.enforce(decision.action)
        if not safety.get("allowed", True):
            return {
                "state": state,
                "decision": decision,
                "blocked": True,
                "reason": safety.get("reason"),
            }

        result = self.decision_engine.execute_action(decision)
        feedback = PerformanceFeedback(success_rate=1.0 if result else 0.0)
        self.decision_engine.incorporate_feedback(decision, feedback)
        self.performance_monitor.record_metric(
            "decision_engine", "success_rate", feedback.success_rate
        )

        return {
            "state": state,
            "decision": decision,
            "result": result,
        }
