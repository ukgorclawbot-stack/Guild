"""
Meta-learning framework for adaptive strategy selection.

This module implements meta-learning algorithms that enable rapid adaptation
to new scenarios by leveraging experience from similar situations.
"""

import asyncio
import math
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

try:
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    np = None
from loguru import logger

from .strategy_optimizer import GameState, Objective, Strategy


@dataclass
class ScenarioContext:
    """Represents the context of a game scenario for meta-learning."""

    context_id: str = field(default_factory=lambda: f"ctx_{uuid4().hex[:8]}")
    threat_level: float = 0.0
    resource_availability: float = 1.0
    objective_priorities: Dict[str, float] = field(default_factory=dict)
    environmental_factors: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    def to_feature_vector(self) -> Any:
        """Convert scenario context to feature vector for ML algorithms."""
        features = [
            self.threat_level,
            self.resource_availability,
        ]

        # Add objective priorities (normalized)
        priority_sum = sum(self.objective_priorities.values()) or 1.0
        for obj_type in ["efficiency", "safety", "speed", "resource_conservation"]:
            priority = self.objective_priorities.get(obj_type, 0.0) / priority_sum
            features.append(priority)

        # Add environmental factors
        env_features = [
            self.environmental_factors.get("enemy_count", 0) / 10.0,  # Normalize
            self.environmental_factors.get("item_count", 0) / 5.0,  # Normalize
            self.environmental_factors.get("map_complexity", 0.5),  # Default medium
        ]
        features.extend(env_features)

        if np is None:
            return [float(value) for value in features]
        return np.array(features, dtype=np.float32)

    def calculate_similarity(self, other: "ScenarioContext") -> float:
        """Calculate similarity between two scenario contexts."""
        self_features = self.to_feature_vector()
        other_features = other.to_feature_vector()
        if np is None:
            diff = [
                float(a) - float(b) for a, b in zip(self_features, other_features)
            ]
            distance = math.sqrt(sum(value * value for value in diff))
            max_distance = math.sqrt(len(diff)) if diff else 1.0
        else:
            # Euclidean distance normalized to [0, 1] similarity
            distance = np.linalg.norm(self_features - other_features)
            max_distance = np.sqrt(len(self_features))  # Maximum possible distance
        similarity = 1.0 - (distance / max_distance)

        return max(0.0, min(1.0, similarity))


@dataclass
class StrategyExperience:
    """Represents experience from executing a strategy in a specific context."""

    experience_id: str = field(default_factory=lambda: f"exp_{uuid4().hex[:8]}")
    scenario_context: ScenarioContext = field(default_factory=ScenarioContext)
    strategy: Strategy = field(default_factory=Strategy)
    outcome: Dict[str, float] = field(default_factory=dict)
    success: bool = False
    execution_time: float = 0.0
    timestamp: float = field(default_factory=time.time)

    def calculate_performance_score(self) -> float:
        """Calculate overall performance score for this experience."""
        if not self.outcome:
            return 0.0 if not self.success else 0.5

        # Weighted combination of outcome metrics
        weights = {
            "efficiency": 0.3,
            "safety": 0.25,
            "success_rate": 0.25,
            "speed": 0.2,
        }

        score = 0.0
        total_weight = 0.0

        for metric, weight in weights.items():
            if metric in self.outcome:
                score += self.outcome[metric] * weight
                total_weight += weight

        # Normalize by actual weights used
        if total_weight > 0:
            score /= total_weight

        # Bonus for success
        if self.success:
            score = min(1.0, score * 1.1)

        return score


class MetaLearningEngine:
    """
    Meta-learning engine for adaptive strategy selection.

    Implements experience-based learning that enables rapid adaptation
    to new scenarios by leveraging knowledge from similar past experiences.
    """

    def __init__(
        self,
        similarity_threshold: float = 0.7,
        max_experiences: int = 1000,
        adaptation_rate: float = 0.1,
    ):
        self.similarity_threshold = similarity_threshold
        self.max_experiences = max_experiences
        self.adaptation_rate = adaptation_rate

        # Experience storage
        self.experiences: List[StrategyExperience] = []
        self.context_clusters: Dict[str, List[StrategyExperience]] = defaultdict(list)

        # Meta-learning statistics
        self.adaptation_attempts = 0
        self.successful_adaptations = 0
        self.average_adaptation_time = 0.0

    def extract_scenario_context(
        self,
        game_state: GameState,
        objectives: List[Objective],
    ) -> ScenarioContext:
        """Extract scenario context from game state and objectives."""
        # Calculate threat level
        threat_level = game_state.get_threat_level()

        # Calculate resource availability
        resource_status = game_state.get_resource_status()

        # Extract objective priorities
        objective_priorities = {}
        total_weight = sum(obj.weight for obj in objectives)
        if total_weight > 0:
            for obj in objectives:
                objective_priorities[obj.objective_type.value] = (
                    obj.weight / total_weight
                )

        # Extract environmental factors
        environmental_factors = {
            "enemy_count": len(game_state.enemies),
            "item_count": len(game_state.items),
            "map_complexity": 0.5,  # Default - could be enhanced with actual map analysis
            "player_hp_ratio": game_state.player_hp / 100.0,
            "player_mp_ratio": game_state.player_mp / 100.0,
        }

        return ScenarioContext(
            threat_level=threat_level,
            resource_availability=resource_status,
            objective_priorities=objective_priorities,
            environmental_factors=environmental_factors,
        )

    def find_similar_experiences(
        self,
        target_context: ScenarioContext,
        min_similarity: Optional[float] = None,
    ) -> List[Tuple[StrategyExperience, float]]:
        """Find experiences similar to the target context."""
        min_similarity = min_similarity or self.similarity_threshold
        similar_experiences = []

        for experience in self.experiences:
            similarity = target_context.calculate_similarity(
                experience.scenario_context
            )

            if similarity >= min_similarity:
                similar_experiences.append((experience, similarity))

        # Sort by similarity (descending)
        similar_experiences.sort(key=lambda x: x[1], reverse=True)

        return similar_experiences

    async def adapt_strategy_to_context(
        self,
        base_strategy: Strategy,
        target_context: ScenarioContext,
        max_attempts: int = 10,
    ) -> Tuple[Strategy, bool]:
        """
        Adapt a strategy to a new context using meta-learning.

        Args:
            base_strategy: Base strategy to adapt
            target_context: Target scenario context
            max_attempts: Maximum adaptation attempts

        Returns:
            Tuple of (adapted_strategy, success_flag)
        """
        start_time = time.time()
        self.adaptation_attempts += 1

        # Find similar experiences
        similar_experiences = self.find_similar_experiences(target_context)

        if not similar_experiences:
            # No similar experiences - return base strategy
            return base_strategy, False

        # Analyze successful strategies from similar contexts
        successful_strategies = [
            exp
            for exp, similarity in similar_experiences
            if exp.success and exp.calculate_performance_score() > 0.6
        ]

        if not successful_strategies:
            # No successful similar experiences
            return base_strategy, False

        # Create adapted strategy based on successful patterns
        adapted_strategy = await self._create_adapted_strategy(
            base_strategy, successful_strategies, target_context
        )

        # Record adaptation time
        adaptation_time = time.time() - start_time
        self.average_adaptation_time = (
            self.average_adaptation_time * 0.9 + adaptation_time * 0.1
        )

        self.successful_adaptations += 1
        return adapted_strategy, True

    async def _create_adapted_strategy(
        self,
        base_strategy: Strategy,
        successful_experiences: List[StrategyExperience],
        target_context: ScenarioContext,
    ) -> Strategy:
        """Create an adapted strategy based on successful experiences."""
        # Analyze patterns in successful strategies
        action_patterns = defaultdict(int)
        confidence_adjustments = []
        risk_adjustments = []

        for experience in successful_experiences:
            strategy = experience.strategy

            # Count action types
            for action in strategy.actions:
                action_patterns[action.action_type] += 1

            # Collect performance adjustments
            performance_score = experience.calculate_performance_score()
            confidence_adjustments.append(strategy.confidence * performance_score)
            risk_adjustments.append(strategy.risk_level * (1.0 - performance_score))

        # Create adapted strategy
        adapted_strategy = Strategy(
            actions=base_strategy.actions.copy(),
            objectives=base_strategy.objectives.copy(),
            confidence=base_strategy.confidence,
            risk_level=base_strategy.risk_level,
            estimated_duration=base_strategy.estimated_duration,
            expected_outcome=base_strategy.expected_outcome.copy(),
        )

        # Apply adaptations based on successful patterns
        if confidence_adjustments:
            avg_confidence = sum(confidence_adjustments) / len(confidence_adjustments)
            adapted_strategy.confidence = (
                base_strategy.confidence * (1.0 - self.adaptation_rate)
                + avg_confidence * self.adaptation_rate
            )

        if risk_adjustments:
            avg_risk = sum(risk_adjustments) / len(risk_adjustments)
            adapted_strategy.risk_level = (
                base_strategy.risk_level * (1.0 - self.adaptation_rate)
                + avg_risk * self.adaptation_rate
            )

        # Adjust strategy based on context
        adapted_strategy = self._apply_context_adaptations(
            adapted_strategy, target_context
        )

        return adapted_strategy

    def _apply_context_adaptations(
        self,
        strategy: Strategy,
        context: ScenarioContext,
    ) -> Strategy:
        """Apply context-specific adaptations to strategy."""
        # High threat context - increase defensive measures
        if context.threat_level > 0.7:
            strategy.risk_level = max(0.0, strategy.risk_level - 0.1)

            # Add defensive actions if not present
            from .strategy_optimizer import ActionType, GameAction

            has_defense = any(
                action.action_type == ActionType.DEFEND for action in strategy.actions
            )
            if not has_defense:
                defend_action = GameAction(
                    action_type=ActionType.DEFEND,
                    parameters={"defense_type": "block"},
                    expected_duration=1.0,
                )
                strategy.actions.insert(0, defend_action)

        # Low resource context - prioritize conservation
        if context.resource_availability < 0.3:
            # Reduce resource-intensive actions
            strategy.actions = [
                action
                for action in strategy.actions
                if action.action_type != ActionType.CAST_SPELL
                or action.parameters.get("mana_cost", 0) < 15
            ]

        # Update expected outcomes based on context
        if "safety" in strategy.expected_outcome:
            safety_bonus = 0.1 if context.threat_level < 0.3 else -0.1
            strategy.expected_outcome["safety"] = max(
                0.0, min(1.0, strategy.expected_outcome["safety"] + safety_bonus)
            )

        return strategy

    def record_experience(
        self,
        scenario_context: ScenarioContext,
        strategy: Strategy,
        outcome: Dict[str, float],
        success: bool,
        execution_time: float,
    ):
        """Record a strategy execution experience for learning."""
        experience = StrategyExperience(
            scenario_context=scenario_context,
            strategy=strategy,
            outcome=outcome,
            success=success,
            execution_time=execution_time,
        )

        self.experiences.append(experience)

        # Maintain experience limit
        if len(self.experiences) > self.max_experiences:
            # Remove oldest experiences
            self.experiences = self.experiences[-self.max_experiences :]

        # Update context clusters for faster retrieval
        self._update_context_clusters(experience)

    def _update_context_clusters(self, experience: StrategyExperience):
        """Update context clusters for efficient similarity search."""
        # Simple clustering based on threat level and resource availability
        threat_bucket = (
            "high"
            if experience.scenario_context.threat_level > 0.6
            else "medium" if experience.scenario_context.threat_level > 0.3 else "low"
        )
        resource_bucket = (
            "high"
            if experience.scenario_context.resource_availability > 0.6
            else (
                "medium"
                if experience.scenario_context.resource_availability > 0.3
                else "low"
            )
        )

        cluster_key = f"{threat_bucket}_{resource_bucket}"
        self.context_clusters[cluster_key].append(experience)

        # Maintain cluster size limits
        max_cluster_size = self.max_experiences // 10
        if len(self.context_clusters[cluster_key]) > max_cluster_size:
            # Keep most recent experiences
            self.context_clusters[cluster_key] = self.context_clusters[cluster_key][
                -max_cluster_size:
            ]

    def get_meta_learning_metrics(self) -> Dict[str, Any]:
        """Get metrics about meta-learning performance."""
        success_rate = self.successful_adaptations / max(1, self.adaptation_attempts)

        return {
            "total_experiences": len(self.experiences),
            "adaptation_attempts": self.adaptation_attempts,
            "successful_adaptations": self.successful_adaptations,
            "adaptation_success_rate": success_rate,
            "average_adaptation_time": self.average_adaptation_time,
            "context_clusters": len(self.context_clusters),
            "similarity_threshold": self.similarity_threshold,
        }

    def optimize_parameters(self, performance_feedback: Dict[str, float]):
        """Optimize meta-learning parameters based on performance feedback."""
        # Adjust similarity threshold based on adaptation success rate
        current_success_rate = self.successful_adaptations / max(
            1, self.adaptation_attempts
        )

        if current_success_rate < 0.5:
            # Lower threshold to find more similar experiences
            self.similarity_threshold = max(0.3, self.similarity_threshold - 0.05)
        elif current_success_rate > 0.8:
            # Raise threshold to be more selective
            self.similarity_threshold = min(0.9, self.similarity_threshold + 0.02)

        # Adjust adaptation rate based on feedback
        if "adaptation_quality" in performance_feedback:
            quality = performance_feedback["adaptation_quality"]
            if quality > 0.8:
                self.adaptation_rate = min(0.3, self.adaptation_rate + 0.01)
            elif quality < 0.5:
                self.adaptation_rate = max(0.05, self.adaptation_rate - 0.01)


class ContextAwareStrategySelector:
    """
    Context-aware strategy selector that chooses optimal strategies
    based on current scenario context and historical performance.
    """

    def __init__(self, meta_learning_engine: MetaLearningEngine):
        self.meta_learning_engine = meta_learning_engine
        self.selection_history: List[Dict[str, Any]] = []

    async def select_optimal_strategy(
        self,
        candidate_strategies: List[Strategy],
        scenario_context: ScenarioContext,
        selection_criteria: Optional[Dict[str, float]] = None,
    ) -> Tuple[Strategy, float]:
        """
        Select the optimal strategy for the given scenario context.

        Args:
            candidate_strategies: List of candidate strategies
            scenario_context: Current scenario context
            selection_criteria: Optional criteria weights for selection

        Returns:
            Tuple of (selected_strategy, confidence_score)
        """
        if not candidate_strategies:
            raise ValueError("No candidate strategies provided")

        if len(candidate_strategies) == 1:
            return candidate_strategies[0], 1.0

        # Find similar experiences for context-aware selection
        similar_experiences = self.meta_learning_engine.find_similar_experiences(
            scenario_context, min_similarity=0.5
        )

        # Score each candidate strategy
        strategy_scores = []

        for strategy in candidate_strategies:
            score = await self._score_strategy_for_context(
                strategy, scenario_context, similar_experiences, selection_criteria
            )
            strategy_scores.append((strategy, score))

        # Select strategy with highest score
        strategy_scores.sort(key=lambda x: x[1], reverse=True)
        selected_strategy, confidence = strategy_scores[0]

        # Record selection for learning
        self.selection_history.append(
            {
                "timestamp": time.time(),
                "scenario_context": scenario_context,
                "selected_strategy": selected_strategy,
                "confidence": confidence,
                "num_candidates": len(candidate_strategies),
            }
        )

        return selected_strategy, confidence

    async def _score_strategy_for_context(
        self,
        strategy: Strategy,
        context: ScenarioContext,
        similar_experiences: List[Tuple[StrategyExperience, float]],
        selection_criteria: Optional[Dict[str, float]],
    ) -> float:
        """Score a strategy for the given context."""
        base_score = strategy.confidence

        # Context compatibility score
        context_score = self._calculate_context_compatibility(strategy, context)

        # Historical performance score
        historical_score = self._calculate_historical_performance(
            strategy, similar_experiences
        )

        # Selection criteria score
        criteria_score = self._calculate_criteria_score(strategy, selection_criteria)

        # Weighted combination
        weights = {
            "base": 0.3,
            "context": 0.3,
            "historical": 0.25,
            "criteria": 0.15,
        }

        total_score = (
            weights["base"] * base_score
            + weights["context"] * context_score
            + weights["historical"] * historical_score
            + weights["criteria"] * criteria_score
        )

        return total_score

    def _calculate_context_compatibility(
        self,
        strategy: Strategy,
        context: ScenarioContext,
    ) -> float:
        """Calculate how well a strategy fits the current context."""
        compatibility = 0.5  # Base compatibility

        # High threat context favors defensive strategies
        if context.threat_level > 0.7:
            if strategy.risk_level < 0.4:
                compatibility += 0.3
            else:
                compatibility -= 0.2

        # Low resource context favors conservative strategies
        if context.resource_availability < 0.4:
            resource_intensive_actions = sum(
                1
                for action in strategy.actions
                if action.action_type.value in ["cast_spell", "attack"]
            )
            if resource_intensive_actions <= len(strategy.actions) * 0.5:
                compatibility += 0.2
            else:
                compatibility -= 0.3

        # Objective alignment
        for obj_type, priority in context.objective_priorities.items():
            if obj_type in strategy.expected_outcome:
                outcome_value = strategy.expected_outcome[obj_type]
                alignment = outcome_value * priority
                compatibility += alignment * 0.1

        return max(0.0, min(1.0, compatibility))

    def _calculate_historical_performance(
        self,
        strategy: Strategy,
        similar_experiences: List[Tuple[StrategyExperience, float]],
    ) -> float:
        """Calculate historical performance score based on similar experiences."""
        if not similar_experiences:
            return 0.5  # Neutral score for no history

        # Find experiences with similar strategies
        similar_strategy_experiences = []

        for experience, context_similarity in similar_experiences:
            strategy_similarity = self._calculate_strategy_similarity(
                strategy, experience.strategy
            )

            if strategy_similarity > 0.6:  # Similar strategy threshold
                performance_score = experience.calculate_performance_score()
                weighted_score = (
                    performance_score * context_similarity * strategy_similarity
                )
                similar_strategy_experiences.append(weighted_score)

        if not similar_strategy_experiences:
            return 0.5  # No similar strategy history

        # Average weighted performance
        return sum(similar_strategy_experiences) / len(similar_strategy_experiences)

    def _calculate_strategy_similarity(
        self, strategy_a: Strategy, strategy_b: Strategy
    ) -> float:
        """Calculate similarity between two strategies."""
        # Action type similarity
        actions_a = set(action.action_type for action in strategy_a.actions)
        actions_b = set(action.action_type for action in strategy_b.actions)

        if not actions_a and not actions_b:
            action_similarity = 1.0
        elif not actions_a or not actions_b:
            action_similarity = 0.0
        else:
            intersection = len(actions_a & actions_b)
            union = len(actions_a | actions_b)
            action_similarity = intersection / union

        # Confidence and risk similarity
        confidence_similarity = 1.0 - abs(strategy_a.confidence - strategy_b.confidence)
        risk_similarity = 1.0 - abs(strategy_a.risk_level - strategy_b.risk_level)

        # Overall similarity
        return (action_similarity + confidence_similarity + risk_similarity) / 3.0

    def _calculate_criteria_score(
        self,
        strategy: Strategy,
        selection_criteria: Optional[Dict[str, float]],
    ) -> float:
        """Calculate score based on selection criteria."""
        if not selection_criteria:
            return 0.5  # Neutral score

        total_score = 0.0
        total_weight = 0.0

        for criterion, weight in selection_criteria.items():
            if criterion in strategy.expected_outcome:
                score = strategy.expected_outcome[criterion]
                total_score += score * weight
                total_weight += weight
            elif criterion == "confidence":
                total_score += strategy.confidence * weight
                total_weight += weight
            elif criterion == "safety":
                safety_score = 1.0 - strategy.risk_level
                total_score += safety_score * weight
                total_weight += weight

        return total_score / max(1.0, total_weight)

    def get_selection_metrics(self) -> Dict[str, Any]:
        """Get metrics about strategy selection performance."""
        if not self.selection_history:
            return {"total_selections": 0}

        recent_selections = self.selection_history[-20:]  # Last 20 selections

        return {
            "total_selections": len(self.selection_history),
            "average_confidence": sum(s["confidence"] for s in recent_selections)
            / len(recent_selections),
            "average_candidates": sum(s["num_candidates"] for s in recent_selections)
            / len(recent_selections),
            "selection_frequency": len(recent_selections)
            / max(
                1, (time.time() - recent_selections[0]["timestamp"]) / 3600  # Per hour
            ),
        }
