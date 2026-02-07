"""Decision engine for game automation (GAM-compatible)."""

from __future__ import annotations

from typing import Any, Dict, List

from .types import Action, Decision, GameState, PerformanceFeedback, _utcnow


class DecisionEngine:
    """Minimal decision engine with batching, scaling, and feedback hooks."""

    def make_decision(
        self, game_state: GameState, available_actions: List[Action]
    ) -> Decision:
        action = (
            available_actions[0] if available_actions else Action(action_type="noop")
        )
        return Decision(
            action=action,
            confidence=game_state.confidence,
            reasoning="default_selection",
            expected_outcome={"confidence": game_state.confidence},
            priority=1,
            timestamp=_utcnow(),
        )

    def batch_decisions(self, requests: List[Dict[str, Any]]) -> List[Decision]:
        decisions = []
        for request in requests:
            game_state = request["game_state"]
            actions = request.get("available_actions", [])
            decisions.append(self.make_decision(game_state, actions))
        return decisions

    def scale_decision(self, decision: Decision, resource_level: float) -> Decision:
        scale = max(0.0, min(1.0, resource_level))
        return Decision(
            action=decision.action,
            confidence=decision.confidence * scale,
            reasoning=decision.reasoning,
            expected_outcome=decision.expected_outcome,
            priority=decision.priority,
            timestamp=decision.timestamp,
        )

    def assess_quality(self, decision: Decision, load_factor: float) -> float:
        normalized_load = max(0.0, min(1.0, load_factor))
        return max(0.0, decision.confidence * (1.0 - normalized_load))

    def prioritize_decisions(self, decisions: List[Decision]) -> List[Decision]:
        return sorted(decisions, key=lambda d: d.priority, reverse=True)

    def execute_action(self, decision: Decision) -> Dict[str, Any]:
        return {
            "action": decision.action.action_type,
            "status": "executed",
            "timestamp": decision.timestamp.isoformat(),
        }

    def incorporate_feedback(
        self, decision: Decision, result: PerformanceFeedback
    ) -> None:
        if result.success_rate < 0.5:
            decision.confidence = max(0.0, decision.confidence - 0.1)
        else:
            decision.confidence = min(1.0, decision.confidence + 0.05)
        decision.expected_outcome = {
            **decision.expected_outcome,
            "last_feedback_reward": result.reward,
        }
        return None
