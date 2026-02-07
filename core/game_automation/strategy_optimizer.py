"""
Strategy Optimizer with ML-powered optimization for Game Automation Maximization.

This module implements Monte Carlo Tree Search for strategy exploration,
strategy representation and evaluation framework, multi-objective optimization,
and meta-learning for adaptive strategy selection.
"""

import asyncio
import math
import random
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, cast
from uuid import uuid4

from loguru import logger

from .state_types import AudioState, StructuredState, VisualState

class ActionType(Enum):
    """Types of actions available in game automation."""

    MOVE = "move"
    ATTACK = "attack"
    DEFEND = "defend"
    CAST_SPELL = "cast_spell"
    USE_ITEM = "use_item"
    INTERACT = "interact"
    WAIT = "wait"
    RETREAT = "retreat"


class ObjectiveType(Enum):
    """Types of objectives for strategy optimization."""

    EFFICIENCY = "efficiency"
    SAFETY = "safety"
    SUCCESS_RATE = "success_rate"
    SPEED = "speed"
    RESOURCE_CONSERVATION = "resource_conservation"


@dataclass
class GameAction:
    """Represents a single game action with parameters."""

    action_id: str = field(default_factory=lambda: f"action_{uuid4().hex[:8]}")
    action_type: ActionType = ActionType.WAIT
    parameters: Dict[str, Any] = field(default_factory=dict)
    expected_duration: float = 1.0
    confidence: float = 1.0
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_id": self.action_id,
            "action_type": self.action_type.value,
            "parameters": self.parameters,
            "expected_duration": self.expected_duration,
            "confidence": self.confidence,
            "timestamp": self.timestamp,
        }


@dataclass
class GameState:
    """Enhanced game state representation for strategy optimization."""

    state_id: str = field(default_factory=lambda: f"state_{uuid4().hex[:8]}")
    visual: Optional[VisualState] = None
    audio: Optional[AudioState] = None
    structured: Optional[StructuredState] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    player_hp: int = 100
    player_mp: int = 50
    player_position: Tuple[float, float] = (0.0, 0.0)
    enemies: List[Dict[str, Any]] = field(default_factory=list)
    items: List[Dict[str, Any]] = field(default_factory=list)
    objectives: List[str] = field(default_factory=list)
    environment: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        timestamp_value = (
            self.timestamp.isoformat()
            if hasattr(self.timestamp, "isoformat")
            else self.timestamp
        )
        return {
            "state_id": self.state_id,
            "visual": (
                self.visual.__dict__ if isinstance(self.visual, VisualState) else None
            ),
            "audio": self.audio.__dict__ if isinstance(self.audio, AudioState) else None,
            "structured": (
                self.structured.__dict__
                if isinstance(self.structured, StructuredState)
                else None
            ),
            "metadata": self.metadata,
            "confidence": self.confidence,
            "player_hp": self.player_hp,
            "player_mp": self.player_mp,
            "player_position": self.player_position,
            "enemies": self.enemies,
            "items": self.items,
            "objectives": self.objectives,
            "environment": self.environment,
            "timestamp": timestamp_value,
        }

    def get_threat_level(self) -> float:
        """Calculate threat level based on enemies."""
        if not self.enemies:
            return 0.0

        total_threat = sum(
            enemy.get("power", 10) * enemy.get("hp", 100) / 100.0
            for enemy in self.enemies
        )
        return min(1.0, total_threat / 100.0)

    def get_resource_status(self) -> float:
        """Get resource status as a ratio (0.0 = critical, 1.0 = full)."""
        hp_ratio = self.player_hp / 100.0
        mp_ratio = self.player_mp / 100.0
        return (hp_ratio + mp_ratio) / 2.0


@dataclass
class Objective:
    """Represents an optimization objective with weight."""

    objective_type: ObjectiveType
    weight: float = 1.0
    target_value: Optional[float] = None
    current_value: float = 0.0

    def calculate_score(self, strategy_result: Dict[str, Any]) -> float:
        """Calculate objective score for a strategy result."""
        if self.objective_type == ObjectiveType.EFFICIENCY:
            return strategy_result.get("efficiency", 0.0) * self.weight
        elif self.objective_type == ObjectiveType.SAFETY:
            return strategy_result.get("safety", 0.0) * self.weight
        elif self.objective_type == ObjectiveType.SUCCESS_RATE:
            return strategy_result.get("success_rate", 0.0) * self.weight
        elif self.objective_type == ObjectiveType.SPEED:
            return strategy_result.get("speed", 0.0) * self.weight
        elif self.objective_type == ObjectiveType.RESOURCE_CONSERVATION:
            return strategy_result.get("resource_conservation", 0.0) * self.weight
        return 0.0


@dataclass
class Strategy:
    """Represents a complete strategy with actions and evaluation."""

    strategy_id: str = field(default_factory=lambda: f"strategy_{uuid4().hex[:8]}")
    actions: List[GameAction] = field(default_factory=list)
    objectives: List[Objective] = field(default_factory=list)
    expected_outcome: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    risk_level: float = 0.5
    estimated_duration: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)

    def calculate_total_score(self, strategy_result: Dict[str, Any]) -> float:
        """Calculate total weighted score across all objectives."""
        if not self.objectives:
            return 0.0

        total_score = sum(
            obj.calculate_score(strategy_result) for obj in self.objectives
        )
        total_weight = sum(obj.weight for obj in self.objectives)

        return total_score / total_weight if total_weight > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "strategy_id": self.strategy_id,
            "actions": [action.to_dict() for action in self.actions],
            "objectives": [
                {
                    "type": obj.objective_type.value,
                    "weight": obj.weight,
                    "target_value": obj.target_value,
                    "current_value": obj.current_value,
                }
                for obj in self.objectives
            ],
            "expected_outcome": self.expected_outcome,
            "confidence": self.confidence,
            "risk_level": self.risk_level,
            "estimated_duration": self.estimated_duration,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


@dataclass
class StrategyPerformanceSnapshot:
    strategy_id: str
    success_rate: float
    latency_ms: float
    reward: float
    recorded_at: float = field(default_factory=time.time)


class StrategyPerformanceTracker:
    """Track performance history and detect underperforming strategies."""

    def __init__(self) -> None:
        self.history: Dict[str, List[StrategyPerformanceSnapshot]] = {}

    def record(
        self, strategy: Strategy, success_rate: float, latency_ms: float, reward: float
    ) -> StrategyPerformanceSnapshot:
        snapshot = StrategyPerformanceSnapshot(
            strategy_id=strategy.strategy_id,
            success_rate=success_rate,
            latency_ms=latency_ms,
            reward=reward,
        )
        self.history.setdefault(strategy.strategy_id, []).append(snapshot)
        return snapshot

    def latest(self, strategy_id: str) -> Optional[StrategyPerformanceSnapshot]:
        records = self.history.get(strategy_id)
        if not records:
            return None
        return records[-1]

    def needs_recovery(self, strategy_id: str, threshold: float = 0.5) -> bool:
        latest = self.latest(strategy_id)
        return latest is not None and latest.success_rate < threshold


class MCTSNode:
    """Monte Carlo Tree Search node for strategy exploration."""

    def __init__(
        self,
        game_state: GameState,
        action: Optional[GameAction] = None,
        parent: Optional["MCTSNode"] = None,
    ):
        self.game_state = game_state
        self.action = action
        self.parent = parent
        self.children: List["MCTSNode"] = []
        self.visits = 0
        self.total_reward = 0.0
        self.untried_actions: List[GameAction] = []
        self._initialize_untried_actions()

    def _initialize_untried_actions(self):
        """Initialize list of untried actions based on game state."""
        # Generate possible actions based on current game state
        possible_actions = []

        # Movement actions
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            new_x = self.game_state.player_position[0] + dx * 50
            new_y = self.game_state.player_position[1] + dy * 50
            possible_actions.append(
                GameAction(
                    action_type=ActionType.MOVE,
                    parameters={"x": new_x, "y": new_y},
                    expected_duration=2.0,
                )
            )

        # Combat actions if enemies present
        if self.game_state.enemies:
            possible_actions.append(
                GameAction(
                    action_type=ActionType.ATTACK,
                    parameters={"target": "nearest_enemy"},
                    expected_duration=1.5,
                )
            )
            possible_actions.append(
                GameAction(
                    action_type=ActionType.DEFEND,
                    parameters={"defense_type": "block"},
                    expected_duration=1.0,
                )
            )

        # Spell actions if MP available
        if self.game_state.player_mp > 10:
            possible_actions.append(
                GameAction(
                    action_type=ActionType.CAST_SPELL,
                    parameters={"spell": "heal", "mana_cost": 15},
                    expected_duration=2.0,
                )
            )
            if self.game_state.enemies:
                possible_actions.append(
                    GameAction(
                        action_type=ActionType.CAST_SPELL,
                        parameters={"spell": "fireball", "mana_cost": 20},
                        expected_duration=2.5,
                    )
                )

        # Item usage if items available
        if self.game_state.items:
            possible_actions.append(
                GameAction(
                    action_type=ActionType.USE_ITEM,
                    parameters={"item": "health_potion"},
                    expected_duration=1.0,
                )
            )

        # Wait action (always available)
        possible_actions.append(
            GameAction(
                action_type=ActionType.WAIT,
                parameters={"duration": 1.0},
                expected_duration=1.0,
            )
        )

        self.untried_actions = possible_actions

    def is_fully_expanded(self) -> bool:
        """Check if all possible actions have been tried."""
        return len(self.untried_actions) == 0

    def is_terminal(self) -> bool:
        """Check if this is a terminal node."""
        # Terminal conditions: no HP, all objectives complete, or max depth
        return (
            self.game_state.player_hp <= 0
            or len(self.game_state.objectives) == 0
            or self._get_depth() >= 10
        )

    def _get_depth(self) -> int:
        """Get depth of this node in the tree."""
        depth = 0
        node = self.parent
        while node is not None:
            depth += 1
            node = node.parent
        return depth

    def ucb1_score(self, exploration_constant: float = math.sqrt(2)) -> float:
        """Calculate UCB1 score for node selection."""
        if self.visits == 0:
            return float("inf")

        if self.parent is None or self.parent.visits == 0:
            return self.total_reward / self.visits

        exploitation = self.total_reward / self.visits
        exploration = exploration_constant * math.sqrt(
            math.log(self.parent.visits) / self.visits
        )
        return exploitation + exploration

    def select_child(self) -> "MCTSNode":
        """Select child with highest UCB1 score."""
        return max(self.children, key=lambda child: child.ucb1_score())

    def expand(self) -> "MCTSNode":
        """Expand node by adding a new child."""
        if not self.untried_actions:
            return self

        action = self.untried_actions.pop()
        new_state = self._simulate_action(action)
        child = MCTSNode(new_state, action, self)
        self.children.append(child)
        return child

    def _simulate_action(self, action: GameAction) -> GameState:
        """Simulate the effect of an action on the game state."""
        # Create a copy of the current state
        new_state = GameState(
            player_hp=self.game_state.player_hp,
            player_mp=self.game_state.player_mp,
            player_position=self.game_state.player_position,
            enemies=self.game_state.enemies.copy(),
            items=self.game_state.items.copy(),
            objectives=self.game_state.objectives.copy(),
            environment=self.game_state.environment.copy(),
        )

        # Apply action effects
        if action.action_type == ActionType.MOVE:
            new_state.player_position = (
                action.parameters.get("x", new_state.player_position[0]),
                action.parameters.get("y", new_state.player_position[1]),
            )
        elif action.action_type == ActionType.ATTACK:
            # Simulate combat
            if new_state.enemies:
                # Remove an enemy (simplified)
                new_state.enemies = new_state.enemies[1:]
                new_state.player_hp = max(0, new_state.player_hp - 5)  # Take damage
        elif action.action_type == ActionType.CAST_SPELL:
            mana_cost = action.parameters.get("mana_cost", 10)
            new_state.player_mp = max(0, new_state.player_mp - mana_cost)

            spell = action.parameters.get("spell", "")
            if spell == "heal":
                new_state.player_hp = min(100, new_state.player_hp + 20)
            elif spell == "fireball" and new_state.enemies:
                new_state.enemies = new_state.enemies[1:]  # Defeat enemy
        elif action.action_type == ActionType.USE_ITEM:
            if new_state.items:
                new_state.items = new_state.items[1:]  # Consume item
                new_state.player_hp = min(100, new_state.player_hp + 15)  # Heal

        return new_state

    def simulate(self) -> float:
        """Simulate random rollout from this node."""
        current_state = self.game_state
        total_reward = 0.0
        steps = 0
        max_steps = 20

        while steps < max_steps and current_state.player_hp > 0:
            # Random action selection for simulation
            available_actions = self._get_available_actions(current_state)
            if not available_actions:
                break

            action = random.choice(available_actions)
            current_state = self._simulate_action_for_rollout(current_state, action)

            # Calculate reward for this step
            step_reward = self._calculate_step_reward(current_state)
            total_reward += step_reward
            steps += 1

        # Final reward based on end state
        final_reward = self._calculate_final_reward(current_state)
        return total_reward + final_reward

    def _get_available_actions(self, state: GameState) -> List[GameAction]:
        """Get available actions for a given state."""
        actions = []

        # Always can wait
        actions.append(GameAction(action_type=ActionType.WAIT))

        # Movement
        actions.append(GameAction(action_type=ActionType.MOVE))

        # Combat if enemies present
        if state.enemies:
            actions.append(GameAction(action_type=ActionType.ATTACK))
            actions.append(GameAction(action_type=ActionType.DEFEND))

        # Spells if MP available
        if state.player_mp > 10:
            actions.append(GameAction(action_type=ActionType.CAST_SPELL))

        # Items if available
        if state.items:
            actions.append(GameAction(action_type=ActionType.USE_ITEM))

        return actions

    def _simulate_action_for_rollout(
        self, state: GameState, action: GameAction
    ) -> GameState:
        """Simplified action simulation for rollout."""
        new_state = GameState(
            player_hp=state.player_hp,
            player_mp=state.player_mp,
            player_position=state.player_position,
            enemies=state.enemies.copy(),
            items=state.items.copy(),
            objectives=state.objectives.copy(),
        )

        # Simplified effects
        if action.action_type == ActionType.ATTACK and new_state.enemies:
            new_state.enemies = new_state.enemies[1:]
            new_state.player_hp = max(0, new_state.player_hp - 3)
        elif action.action_type == ActionType.CAST_SPELL:
            new_state.player_mp = max(0, new_state.player_mp - 10)
            if new_state.enemies:
                new_state.enemies = new_state.enemies[1:]
        elif action.action_type == ActionType.USE_ITEM and new_state.items:
            new_state.items = new_state.items[1:]
            new_state.player_hp = min(100, new_state.player_hp + 10)

        return new_state

    def _calculate_step_reward(self, state: GameState) -> float:
        """Calculate reward for a single step."""
        reward = 0.0

        # Positive reward for being alive
        if state.player_hp > 0:
            reward += 0.1

        # Reward for defeating enemies
        if len(state.enemies) < len(self.game_state.enemies):
            reward += 1.0

        # Penalty for low health
        if state.player_hp < 30:
            reward -= 0.2

        return reward

    def _calculate_final_reward(self, state: GameState) -> float:
        """Calculate final reward based on end state."""
        reward = 0.0

        # Large reward for survival
        if state.player_hp > 0:
            reward += 5.0

        # Reward for completing objectives (no enemies)
        if not state.enemies:
            reward += 10.0

        # Health bonus
        reward += state.player_hp * 0.05

        return reward

    def backpropagate(self, reward: float):
        """Backpropagate reward up the tree."""
        self.visits += 1
        self.total_reward += reward

        if self.parent is not None:
            self.parent.backpropagate(reward)


class StrategyOptimizer:
    """
    ML-powered strategy optimizer using Monte Carlo Tree Search.

    Implements strategy generation, evaluation, and multi-objective optimization
    for game automation scenarios with Pareto frontier analysis.
    """

    adaptation_history: List[Dict[str, Any]]

    def __init__(
        self,
        max_iterations: int = 1000,
        exploration_constant: float = math.sqrt(2),
        time_limit: float = 0.2,  # 200ms default for strategy generation
        enable_meta_learning: bool = True,
    ):
        self.max_iterations = max_iterations
        self.exploration_constant = exploration_constant
        self.time_limit = time_limit
        self.enable_meta_learning = enable_meta_learning
        self.strategy_cache: Dict[str, Strategy] = {}
        self.performance_history: List[Dict[str, Any]] = []

        # Multi-objective optimization components
        self.pareto_analyzer = ParetoFrontierAnalyzer()
        self.ranking_system = StrategyRankingSystem()
        self.performance_tracker = StrategyPerformanceTracker()

        # Meta-learning components
        if self.enable_meta_learning:
            from .meta_learning import MetaLearningEngine, ContextAwareStrategySelector

            self.meta_learning_engine = MetaLearningEngine()
            self.context_selector = ContextAwareStrategySelector(
                self.meta_learning_engine
            )
        else:
            self.meta_learning_engine = None
            self.context_selector = None

        # Adaptation tracking
        self.adaptation_history: List[Dict[str, Any]] = []

    def _iteration_budget(self) -> int:
        budget = int(self.time_limit * 100)
        budget = max(10, budget)
        return min(self.max_iterations, min(100, budget))

    async def generate_strategies(
        self,
        game_state: GameState,
        objectives: List[Objective],
        num_strategies: int = 3,
    ) -> List[Strategy]:
        """
        Generate multiple viable strategies for the given game state.

        Args:
            game_state: Current game state
            objectives: List of optimization objectives
            num_strategies: Number of strategies to generate

        Returns:
            List of generated strategies optimized for multiple objectives
        """
        start_time = time.perf_counter()
        deadline = start_time + self.time_limit
        strategies = []

        # Check cache first
        cache_key = self._get_cache_key(game_state, objectives)
        if cache_key in self.strategy_cache:
            cached_strategy = self.strategy_cache[cache_key]
            # Create variations of cached strategy
            for i in range(num_strategies):
                variation = self._create_strategy_variation(cached_strategy, i)
                strategies.append(variation)
        else:
            # Generate strategies using MCTS
            for i in range(num_strategies):
                strategy = await self._generate_single_strategy(
                    game_state, objectives, deadline=deadline
                )
                strategies.append(strategy)

                # Check time limit
                if time.perf_counter() > deadline:
                    logger.warning(
                        f"Strategy generation time limit exceeded, generated {len(strategies)} strategies"
                    )
                    break

        # Apply multi-objective optimization
        if len(strategies) > 1:
            # Analyze Pareto frontier
            pareto_optimal = self.pareto_analyzer.analyze_pareto_frontier(
                strategies, objectives
            )

            # If we have Pareto-optimal solutions, use them
            if pareto_optimal:
                strategies = pareto_optimal

            # Rank strategies using multi-criteria scoring
            ranked_strategies = self.ranking_system.rank_strategies(
                strategies,
                objectives,
                {"previous_strategies": list(self.strategy_cache.values())},
            )

            # Return top-ranked strategies
            strategies = [
                strategy for strategy, score in ranked_strategies[:num_strategies]
            ]

        # Cache the best strategy
        if strategies:
            best_strategy = strategies[0]  # Already ranked, so first is best
            self.strategy_cache[cache_key] = best_strategy

        # Record performance metrics
        generation_time = time.perf_counter() - start_time
        self.performance_history.append(
            {
                "generation_time": generation_time,
                "num_strategies": len(strategies),
                "cache_hit": cache_key in self.strategy_cache,
                "pareto_frontier_size": len(self.pareto_analyzer.pareto_solutions),
            }
        )

        return strategies

    def generate_strategies_sync(
        self,
        game_state: GameState,
        objectives: List[Objective],
        num_strategies: int = 3,
    ) -> List[Strategy]:
        """Synchronous wrapper for strategy generation."""
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(
                self.generate_strategies(game_state, objectives, num_strategies)
            )
        finally:
            loop.close()

    def select_best_strategy(self, strategies: List[Strategy]) -> Strategy:
        """Select the best strategy by confidence."""
        if not strategies:
            return Strategy()
        return max(strategies, key=lambda strategy: strategy.confidence)

    async def _generate_single_strategy(
        self,
        game_state: GameState,
        objectives: List[Objective],
        deadline: Optional[float] = None,
    ) -> Strategy:
        """Generate a single strategy using MCTS."""
        root = MCTSNode(game_state)

        # MCTS iterations
        iteration_budget = self._iteration_budget()
        for _ in range(iteration_budget):  # Limit for performance
            if deadline and time.perf_counter() >= deadline:
                break
            # Selection
            node = root
            while not node.is_terminal() and node.is_fully_expanded():
                node = node.select_child()

            # Expansion
            if not node.is_terminal():
                node = node.expand()

            # Simulation
            reward = node.simulate()

            # Backpropagation
            node.backpropagate(reward)

        # Extract best path as strategy
        strategy_actions = []
        current_node = root

        while (
            current_node.children and len(strategy_actions) < 5
        ):  # Limit strategy length
            best_child = max(current_node.children, key=lambda c: c.visits)
            if best_child.action:
                strategy_actions.append(best_child.action)
            current_node = best_child

        # Create strategy object
        strategy = Strategy(
            actions=strategy_actions,
            objectives=objectives.copy(),
            confidence=min(1.0, root.total_reward / max(1, root.visits)),
            risk_level=self._calculate_risk_level(strategy_actions, game_state),
            estimated_duration=sum(
                action.expected_duration for action in strategy_actions
            ),
        )

        # Calculate expected outcome
        strategy.expected_outcome = self._calculate_expected_outcome(
            strategy, game_state
        )

        return strategy

    def _get_cache_key(self, game_state: GameState, objectives: List[Objective]) -> str:
        """Generate cache key for strategy caching."""
        state_key = f"hp{game_state.player_hp}_mp{game_state.player_mp}_enemies{len(game_state.enemies)}"
        obj_key = "_".join(
            f"{obj.objective_type.value}{obj.weight}" for obj in objectives
        )
        return f"{state_key}_{obj_key}"

    def _create_strategy_variation(
        self, base_strategy: Strategy, variation_index: int
    ) -> Strategy:
        """Create a variation of an existing strategy."""
        # Create a copy with slight modifications
        new_actions = base_strategy.actions.copy()

        # Add some randomness to create variation
        if new_actions and variation_index > 0:
            # Randomly modify one action parameter
            action_to_modify = random.choice(new_actions)
            if action_to_modify.action_type == ActionType.MOVE:
                # Slightly adjust position
                x = action_to_modify.parameters.get("x", 0)
                y = action_to_modify.parameters.get("y", 0)
                action_to_modify.parameters["x"] = x + random.uniform(-10, 10)
                action_to_modify.parameters["y"] = y + random.uniform(-10, 10)

        return Strategy(
            actions=new_actions,
            objectives=base_strategy.objectives.copy(),
            confidence=base_strategy.confidence * random.uniform(0.9, 1.0),
            risk_level=base_strategy.risk_level * random.uniform(0.9, 1.1),
            estimated_duration=base_strategy.estimated_duration
            * random.uniform(0.95, 1.05),
            expected_outcome=base_strategy.expected_outcome.copy(),
        )

    def _calculate_risk_level(
        self, actions: List[GameAction], game_state: GameState
    ) -> float:
        """Calculate risk level for a strategy."""
        risk = 0.0

        # Base risk from game state
        threat_level = game_state.get_threat_level()
        resource_status = game_state.get_resource_status()

        risk += threat_level * 0.3
        risk += (1.0 - resource_status) * 0.2

        # Risk from actions
        for action in actions:
            if action.action_type == ActionType.ATTACK:
                risk += 0.1
            elif action.action_type == ActionType.CAST_SPELL:
                risk += 0.05
            elif action.action_type == ActionType.DEFEND:
                risk -= 0.05

        return max(0.0, min(1.0, risk))

    def _calculate_expected_outcome(
        self, strategy: Strategy, game_state: GameState
    ) -> Dict[str, Any]:
        """Calculate expected outcome for a strategy."""
        outcome = {
            "efficiency": 0.7,  # Base efficiency
            "safety": 1.0 - strategy.risk_level,
            "success_rate": strategy.confidence,
            "speed": 1.0 / max(1.0, strategy.estimated_duration / 10.0),
            "resource_conservation": 0.8,  # Base conservation
        }

        # Adjust based on actions
        for action in strategy.actions:
            if action.action_type == ActionType.ATTACK:
                outcome["efficiency"] += 0.1
                outcome["speed"] += 0.05
            elif action.action_type == ActionType.DEFEND:
                outcome["safety"] += 0.1
                outcome["resource_conservation"] += 0.05
            elif action.action_type == ActionType.CAST_SPELL:
                outcome["efficiency"] += 0.15
                outcome["resource_conservation"] -= 0.1

        # Normalize values
        for key in outcome:
            outcome[key] = max(0.0, min(1.0, outcome[key]))

        return outcome

    async def optimize_strategy(
        self,
        strategy: Strategy,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> Strategy:
        """
        Optimize an existing strategy based on constraints and objectives.

        Args:
            strategy: Strategy to optimize
            constraints: Optional constraints for optimization

        Returns:
            Optimized strategy
        """
        constraints = constraints or {}

        # Create optimized copy
        optimized_strategy = Strategy(
            actions=strategy.actions.copy(),
            objectives=strategy.objectives.copy(),
            confidence=strategy.confidence,
            risk_level=strategy.risk_level,
            estimated_duration=strategy.estimated_duration,
            expected_outcome=strategy.expected_outcome.copy(),
        )

        # Apply optimizations
        optimized_strategy = self._optimize_action_sequence(optimized_strategy)
        optimized_strategy = self._optimize_for_objectives(optimized_strategy)
        optimized_strategy = self._apply_constraints(optimized_strategy, constraints)

        # Recalculate metrics
        optimized_strategy.confidence = min(1.0, optimized_strategy.confidence * 1.1)
        optimized_strategy.risk_level = max(0.0, optimized_strategy.risk_level * 0.9)

        return optimized_strategy

    def _optimize_action_sequence(self, strategy: Strategy) -> Strategy:
        """Optimize the sequence of actions in a strategy."""
        if len(strategy.actions) <= 1:
            return strategy

        # Simple optimization: move defensive actions earlier if high risk
        if strategy.risk_level > 0.7:
            defensive_actions = [
                action
                for action in strategy.actions
                if action.action_type in [ActionType.DEFEND, ActionType.USE_ITEM]
            ]
            other_actions = [
                action
                for action in strategy.actions
                if action.action_type not in [ActionType.DEFEND, ActionType.USE_ITEM]
            ]
            strategy.actions = defensive_actions + other_actions

        return strategy

    def _optimize_for_objectives(self, strategy: Strategy) -> Strategy:
        """Optimize strategy based on its objectives."""
        for objective in strategy.objectives:
            if (
                objective.objective_type == ObjectiveType.SPEED
                and objective.weight > 0.5
            ):
                # Prioritize faster actions
                strategy.actions.sort(key=lambda a: a.expected_duration)
            elif (
                objective.objective_type == ObjectiveType.SAFETY
                and objective.weight > 0.5
            ):
                # Add more defensive actions
                if not any(
                    a.action_type == ActionType.DEFEND for a in strategy.actions
                ):
                    defend_action = GameAction(
                        action_type=ActionType.DEFEND,
                        parameters={"defense_type": "block"},
                        expected_duration=1.0,
                    )
                    strategy.actions.insert(0, defend_action)

        return strategy

    def _apply_constraints(
        self, strategy: Strategy, constraints: Dict[str, Any]
    ) -> Strategy:
        """Apply constraints to strategy optimization."""
        max_duration = constraints.get("max_duration")
        if max_duration and strategy.estimated_duration > max_duration:
            # Remove actions until under duration limit, but keep at least one action
            while (
                len(strategy.actions) > 1 and strategy.estimated_duration > max_duration
            ):
                strategy.actions.pop()
                strategy.estimated_duration = sum(
                    action.expected_duration for action in strategy.actions
                )

            # If still over duration with one action, reduce its duration
            if strategy.actions and strategy.estimated_duration > max_duration:
                strategy.actions[0].expected_duration = max_duration
                strategy.estimated_duration = max_duration

        max_risk = constraints.get("max_risk")
        if max_risk and strategy.risk_level > max_risk:
            # Add defensive actions to reduce risk
            defend_action = GameAction(
                action_type=ActionType.DEFEND,
                parameters={"defense_type": "block"},
                expected_duration=1.0,
            )
            strategy.actions.insert(0, defend_action)
            strategy.risk_level = max(0.0, strategy.risk_level - 0.2)

        return strategy

    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get performance metrics for the strategy optimizer."""
        base_metrics = {
            "total_strategies_generated": len(self.performance_history),
            "cache_size": len(self.strategy_cache),
            "average_generation_time": (
                sum(h.get("generation_time", 0) for h in self.performance_history)
                / max(1, len(self.performance_history))
            ),
            "cache_hit_rate": (
                sum(1 for h in self.performance_history if h.get("cache_hit", False))
                / max(1, len(self.performance_history))
            ),
        }

        # Add Pareto frontier metrics
        pareto_metrics = self.pareto_analyzer.get_frontier_metrics()

        # Add ranking system metrics
        ranking_metrics = self.ranking_system.get_ranking_metrics()

        return {
            **base_metrics,
            "pareto_frontier": pareto_metrics,
            "ranking_system": ranking_metrics,
        }

    async def adapt_strategy_selection(
        self,
        game_state: GameState,
        objectives: List[Objective],
        context_changes: Dict[str, Any],
        max_adaptation_time: float = 0.2,  # 200ms for adaptation
    ) -> Tuple[List[Strategy], bool]:
        """
        Adapt strategy selection based on context changes within time limit.

        Args:
            game_state: Current game state
            objectives: List of optimization objectives
            context_changes: Dictionary of context changes
            max_adaptation_time: Maximum time allowed for adaptation

        Returns:
            Tuple of (adapted_strategies, adaptation_success)
        """
        start_time = time.time()

        if not self.enable_meta_learning or not self.meta_learning_engine:
            # Fallback to regular strategy generation
            strategies = await self.generate_strategies(game_state, objectives)
            return strategies, False

        # Extract new scenario context
        new_context = self.meta_learning_engine.extract_scenario_context(
            game_state, objectives
        )

        # Apply context changes
        for key, value in context_changes.items():
            if key == "threat_level":
                new_context.threat_level = value
            elif key == "resource_availability":
                new_context.resource_availability = value
            elif key in new_context.environmental_factors:
                new_context.environmental_factors[key] = value

        # Find existing strategies to adapt
        cache_key = self._get_cache_key(game_state, objectives)
        base_strategies = []

        if cache_key in self.strategy_cache:
            base_strategies = [self.strategy_cache[cache_key]]
        else:
            # Generate a quick base strategy
            base_strategy = await self._generate_single_strategy(game_state, objectives)
            base_strategies = [base_strategy]

        # Adapt strategies using meta-learning
        adapted_strategies = []
        adaptation_success = False

        for base_strategy in base_strategies:
            # Check time limit
            if time.time() - start_time > max_adaptation_time:
                break

            adapted_strategy, success = (
                await self.meta_learning_engine.adapt_strategy_to_context(
                    base_strategy, new_context, max_attempts=5  # Reduced for speed
                )
            )

            adapted_strategies.append(adapted_strategy)
            if success:
                adaptation_success = True

        # Record adaptation attempt
        adaptation_time = time.time() - start_time
        self._record_adaptation(
            new_context,
            adapted_strategies[0] if adapted_strategies else None,
            adaptation_success,
        )

        # Verify adaptation time requirement
        if adaptation_time <= max_adaptation_time:
            return adapted_strategies, adaptation_success
        else:
            logger.warning(
                f"Strategy adaptation exceeded time limit: {adaptation_time:.3f}s > {max_adaptation_time:.3f}s"
            )
            return adapted_strategies, False

    def record_strategy_outcome(
        self,
        game_state: GameState,
        objectives: List[Objective],
        strategy: Strategy,
        outcome: Dict[str, float],
        success: bool,
        execution_time: float,
    ):
        """
        Record the outcome of a strategy execution for meta-learning.

        Args:
            game_state: Game state when strategy was executed
            objectives: Objectives that were being optimized
            strategy: Strategy that was executed
            outcome: Measured outcome metrics
            success: Whether the strategy execution was successful
            execution_time: Time taken to execute the strategy
        """
        if not self.enable_meta_learning or not self.meta_learning_engine:
            return

        # Extract scenario context
        scenario_context = self.meta_learning_engine.extract_scenario_context(
            game_state, objectives
        )

        # Record experience for meta-learning
        self.meta_learning_engine.record_experience(
            scenario_context, strategy, outcome, success, execution_time
        )

        # Update ranking system with feedback
        if success and outcome:
            feedback = {}
            if "efficiency" in outcome and outcome["efficiency"] > 0.8:
                feedback["objective_score"] = 0.01  # Increase weight
            if "safety" in outcome and outcome["safety"] > 0.9:
                feedback["robustness"] = 0.01  # Increase weight

            if feedback:
                self.ranking_system.update_performance_weights(feedback)

    def _record_adaptation(
        self,
        scenario_context,
        adapted_strategy: Optional[Strategy],
        success: bool,
    ):
        """Record adaptation attempt for tracking."""
        history = cast(List[Dict[str, Any]], self.adaptation_history)  # type: ignore[has-type]
        history.append(
            {
                "timestamp": time.time(),
                "scenario_context_id": (
                    scenario_context.context_id if scenario_context else None
                ),
                "adapted_strategy_id": (
                    adapted_strategy.strategy_id if adapted_strategy else None
                ),
                "success": success,
            }
        )

        # Maintain history limit
        if len(history) > 100:
            self.adaptation_history = history[-100:]

    def get_meta_learning_metrics(self) -> Dict[str, Any]:
        """Get meta-learning performance metrics."""
        base_metrics = self.get_performance_metrics()

        if not self.enable_meta_learning or not self.meta_learning_engine:
            return {**base_metrics, "meta_learning_enabled": False}

        # Get meta-learning engine metrics
        ml_metrics = self.meta_learning_engine.get_meta_learning_metrics()

        # Get context selector metrics
        selector_metrics = {}
        if self.context_selector:
            selector_metrics = self.context_selector.get_selection_metrics()

        # Calculate adaptation metrics
        history = cast(List[Dict[str, Any]], self.adaptation_history)  # type: ignore[has-type]
        adaptation_metrics = {
            "total_adaptations": len(history),
            "successful_adaptations": sum(1 for a in history if a["success"]),
            "adaptation_success_rate": (
                sum(1 for a in history if a["success"]) / max(1, len(history))
            ),
        }

        return {
            **base_metrics,
            "meta_learning_enabled": True,
            "meta_learning_engine": ml_metrics,
            "context_selector": selector_metrics,
            "adaptation_metrics": adaptation_metrics,
        }

    def track_performance(
        self, strategy: Strategy, feedback: Any
    ) -> StrategyPerformanceSnapshot:
        """Track performance feedback for a strategy."""
        success_rate = float(getattr(feedback, "success_rate", 0.0))
        latency_ms = float(getattr(feedback, "latency_ms", 0.0))
        reward = float(getattr(feedback, "reward", 0.0))
        return self.performance_tracker.record(
            strategy, success_rate=success_rate, latency_ms=latency_ms, reward=reward
        )

    def recover_strategy(
        self,
        strategy: Strategy,
        feedback: Any,
        min_success_rate: float = 0.5,
    ) -> Optional[Strategy]:
        """Generate a fallback strategy when performance drops."""
        success_rate = float(getattr(feedback, "success_rate", 0.0))
        if success_rate >= min_success_rate:
            return None
        fallback_actions = strategy.actions or [GameAction(action_type=ActionType.WAIT)]
        recovered = Strategy(
            strategy_id=f"strategy_{uuid4().hex[:8]}",
            actions=fallback_actions,
            expected_outcome={"recovered_from": strategy.strategy_id},
            confidence=min(1.0, strategy.confidence + 0.1),
            objectives=strategy.objectives,
        )
        return recovered


class ParetoFrontierAnalyzer:
    """
    Pareto frontier analysis for multi-objective strategy optimization.

    Implements Pareto dominance analysis and frontier extraction for
    balancing multiple conflicting objectives in strategy optimization.
    """

    def __init__(self):
        self.pareto_solutions: List[Strategy] = []
        self.objective_weights: Dict[ObjectiveType, float] = {}

    def analyze_pareto_frontier(
        self,
        strategies: List[Strategy],
        objectives: List[Objective],
    ) -> List[Strategy]:
        """
        Analyze strategies and return Pareto-optimal solutions.

        Args:
            strategies: List of strategies to analyze
            objectives: List of objectives for comparison

        Returns:
            List of Pareto-optimal strategies
        """
        if not strategies or not objectives:
            return []

        # Update objective weights
        self.objective_weights = {obj.objective_type: obj.weight for obj in objectives}

        # Calculate objective scores for all strategies
        strategy_scores = []
        for strategy in strategies:
            scores = self._calculate_objective_scores(strategy, objectives)
            strategy_scores.append((strategy, scores))

        # Find Pareto frontier
        pareto_optimal = []

        for i, (strategy_i, scores_i) in enumerate(strategy_scores):
            is_dominated = False

            for j, (strategy_j, scores_j) in enumerate(strategy_scores):
                if i != j and self._dominates(scores_j, scores_i, objectives):
                    is_dominated = True
                    break

            if not is_dominated:
                pareto_optimal.append(strategy_i)

        self.pareto_solutions = pareto_optimal
        return pareto_optimal

    def _calculate_objective_scores(
        self,
        strategy: Strategy,
        objectives: List[Objective],
    ) -> Dict[ObjectiveType, float]:
        """Calculate objective scores for a strategy."""
        scores = {}

        for objective in objectives:
            if objective.objective_type in strategy.expected_outcome:
                # Use expected outcome if available
                outcome_key = objective.objective_type.value
                scores[objective.objective_type] = strategy.expected_outcome.get(
                    outcome_key, 0.0
                )
            else:
                # Calculate score based on strategy properties
                scores[objective.objective_type] = self._estimate_objective_score(
                    strategy, objective.objective_type
                )

        return scores

    def _estimate_objective_score(
        self, strategy: Strategy, objective_type: ObjectiveType
    ) -> float:
        """Estimate objective score based on strategy properties."""
        if objective_type == ObjectiveType.EFFICIENCY:
            # Higher confidence and more actions = higher efficiency
            return strategy.confidence * (1.0 + len(strategy.actions) * 0.1)
        elif objective_type == ObjectiveType.SAFETY:
            # Lower risk = higher safety
            return 1.0 - strategy.risk_level
        elif objective_type == ObjectiveType.SUCCESS_RATE:
            # Use confidence as proxy for success rate
            return strategy.confidence
        elif objective_type == ObjectiveType.SPEED:
            # Shorter duration = higher speed
            return 1.0 / max(1.0, strategy.estimated_duration / 10.0)
        elif objective_type == ObjectiveType.RESOURCE_CONSERVATION:
            # Fewer resource-intensive actions = higher conservation
            resource_cost = sum(
                0.2 if action.action_type == ActionType.CAST_SPELL else 0.1
                for action in strategy.actions
            )
            return max(0.0, 1.0 - resource_cost)

        return 0.5  # Default neutral score

    def _dominates(
        self,
        scores_a: Dict[ObjectiveType, float],
        scores_b: Dict[ObjectiveType, float],
        objectives: List[Objective],
    ) -> bool:
        """
        Check if solution A dominates solution B in Pareto sense.

        A dominates B if A is at least as good as B in all objectives
        and strictly better in at least one objective.
        """
        at_least_as_good = True
        strictly_better = False

        for objective in objectives:
            obj_type = objective.objective_type
            score_a = scores_a.get(obj_type, 0.0)
            score_b = scores_b.get(obj_type, 0.0)

            if score_a < score_b:
                at_least_as_good = False
                break
            elif score_a > score_b:
                strictly_better = True

        return at_least_as_good and strictly_better

    def select_best_compromise(
        self,
        pareto_strategies: List[Strategy],
        objectives: List[Objective],
        preference_weights: Optional[Dict[ObjectiveType, float]] = None,
    ) -> Optional[Strategy]:
        """
        Select the best compromise solution from Pareto frontier.

        Uses weighted sum approach with preference weights to select
        the most preferred solution from the Pareto frontier.
        """
        if not pareto_strategies:
            return None

        if len(pareto_strategies) == 1:
            return pareto_strategies[0]

        # Use preference weights or default to objective weights
        weights = preference_weights or self.objective_weights

        best_strategy = None
        best_score = -1.0

        for strategy in pareto_strategies:
            weighted_score = 0.0
            total_weight = 0.0

            for objective in objectives:
                obj_type = objective.objective_type
                weight = weights.get(obj_type, objective.weight)

                if obj_type in strategy.expected_outcome:
                    outcome_key = obj_type.value
                    score = strategy.expected_outcome.get(outcome_key, 0.0)
                else:
                    score = self._estimate_objective_score(strategy, obj_type)

                weighted_score += score * weight
                total_weight += weight

            # Normalize by total weight
            if total_weight > 0:
                normalized_score = weighted_score / total_weight

                if normalized_score > best_score:
                    best_score = normalized_score
                    best_strategy = strategy

        return best_strategy

    def get_frontier_metrics(self) -> Dict[str, Any]:
        """Get metrics about the current Pareto frontier."""
        if not self.pareto_solutions:
            return {"frontier_size": 0, "coverage": 0.0, "diversity": 0.0}

        # Calculate diversity as average pairwise distance
        diversity = 0.0
        if len(self.pareto_solutions) > 1:
            distances = []
            for i in range(len(self.pareto_solutions)):
                for j in range(i + 1, len(self.pareto_solutions)):
                    strategy_i = self.pareto_solutions[i]
                    strategy_j = self.pareto_solutions[j]

                    # Simple distance based on confidence and risk
                    distance = abs(strategy_i.confidence - strategy_j.confidence) + abs(
                        strategy_i.risk_level - strategy_j.risk_level
                    )
                    distances.append(distance)

            diversity = sum(distances) / len(distances) if distances else 0.0

        return {
            "frontier_size": len(self.pareto_solutions),
            "coverage": min(
                1.0, len(self.pareto_solutions) / 5.0
            ),  # Normalized coverage
            "diversity": diversity,
            "average_confidence": sum(s.confidence for s in self.pareto_solutions)
            / len(self.pareto_solutions),
            "average_risk": sum(s.risk_level for s in self.pareto_solutions)
            / len(self.pareto_solutions),
        }


class StrategyRankingSystem:
    """
    Advanced strategy scoring and ranking system.

    Implements sophisticated ranking algorithms that consider multiple
    factors including objective scores, uncertainty, and robustness.
    """

    def __init__(self):
        self.ranking_history: List[Dict[str, Any]] = []
        self.performance_weights = {
            "objective_score": 0.4,
            "confidence": 0.3,
            "robustness": 0.2,
            "novelty": 0.1,
        }

    def rank_strategies(
        self,
        strategies: List[Strategy],
        objectives: List[Objective],
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Tuple[Strategy, float]]:
        """
        Rank strategies using multi-criteria scoring.

        Args:
            strategies: List of strategies to rank
            objectives: Optimization objectives
            context: Additional context for ranking

        Returns:
            List of (strategy, score) tuples sorted by score (descending)
        """
        context = context or {}
        scored_strategies = []

        for strategy in strategies:
            score = self._calculate_composite_score(strategy, objectives, context)
            scored_strategies.append((strategy, score))

        # Sort by score (descending)
        scored_strategies.sort(key=lambda x: x[1], reverse=True)

        # Record ranking for learning
        self.ranking_history.append(
            {
                "timestamp": time.time(),
                "num_strategies": len(strategies),
                "top_score": scored_strategies[0][1] if scored_strategies else 0.0,
                "score_variance": self._calculate_score_variance(
                    [s[1] for s in scored_strategies]
                ),
            }
        )

        return scored_strategies

    def _calculate_composite_score(
        self,
        strategy: Strategy,
        objectives: List[Objective],
        context: Dict[str, Any],
    ) -> float:
        """Calculate composite score for a strategy."""
        # Objective score (weighted sum of objective achievements)
        objective_score = strategy.calculate_total_score(strategy.expected_outcome)

        # Confidence score
        confidence_score = strategy.confidence

        # Robustness score (inverse of risk)
        robustness_score = 1.0 - strategy.risk_level

        # Novelty score (how different this strategy is from previous ones)
        novelty_score = self._calculate_novelty_score(strategy, context)

        # Composite score
        composite_score = (
            self.performance_weights["objective_score"] * objective_score
            + self.performance_weights["confidence"] * confidence_score
            + self.performance_weights["robustness"] * robustness_score
            + self.performance_weights["novelty"] * novelty_score
        )

        return composite_score

    def _calculate_novelty_score(
        self, strategy: Strategy, context: Dict[str, Any]
    ) -> float:
        """Calculate novelty score based on strategy uniqueness."""
        previous_strategies = context.get("previous_strategies", [])

        if not previous_strategies:
            return 1.0  # First strategy is maximally novel

        # Calculate similarity to previous strategies
        similarities = []
        for prev_strategy in previous_strategies:
            similarity = self._calculate_strategy_similarity(strategy, prev_strategy)
            similarities.append(similarity)

        # Novelty is inverse of maximum similarity
        max_similarity = max(similarities) if similarities else 0.0
        return 1.0 - max_similarity

    def _calculate_strategy_similarity(
        self, strategy_a: Strategy, strategy_b: Strategy
    ) -> float:
        """Calculate similarity between two strategies."""
        # Action type similarity
        actions_a = [action.action_type for action in strategy_a.actions]
        actions_b = [action.action_type for action in strategy_b.actions]

        action_similarity = len(set(actions_a) & set(actions_b)) / max(
            1, len(set(actions_a) | set(actions_b))
        )

        # Confidence similarity
        confidence_similarity = 1.0 - abs(strategy_a.confidence - strategy_b.confidence)

        # Risk similarity
        risk_similarity = 1.0 - abs(strategy_a.risk_level - strategy_b.risk_level)

        # Overall similarity
        return (action_similarity + confidence_similarity + risk_similarity) / 3.0

    def _calculate_score_variance(self, scores: List[float]) -> float:
        """Calculate variance in strategy scores."""
        if len(scores) < 2:
            return 0.0

        mean_score = sum(scores) / len(scores)
        variance = sum((score - mean_score) ** 2 for score in scores) / len(scores)
        return variance

    def update_performance_weights(self, feedback: Dict[str, float]):
        """Update performance weights based on feedback."""
        for key, adjustment in feedback.items():
            if key in self.performance_weights:
                self.performance_weights[key] = max(
                    0.0, min(1.0, self.performance_weights[key] + adjustment)
                )

        # Normalize weights
        total_weight = sum(self.performance_weights.values())
        if total_weight > 0:
            for key in self.performance_weights:
                self.performance_weights[key] /= total_weight

    def get_ranking_metrics(self) -> Dict[str, Any]:
        """Get metrics about the ranking system performance."""
        if not self.ranking_history:
            return {"total_rankings": 0}

        recent_history = self.ranking_history[-10:]  # Last 10 rankings

        return {
            "total_rankings": len(self.ranking_history),
            "average_top_score": sum(h["top_score"] for h in recent_history)
            / len(recent_history),
            "average_score_variance": sum(h["score_variance"] for h in recent_history)
            / len(recent_history),
            "performance_weights": self.performance_weights.copy(),
        }
