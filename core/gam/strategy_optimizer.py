"""Compatibility shim for GAM strategy optimizer."""

from core.game_automation.strategy_optimizer import (
    ActionType,
    GameAction,
    GameState,
    Objective,
    ObjectiveType,
    Strategy,
    StrategyOptimizer,
    StrategyPerformanceSnapshot,
    StrategyPerformanceTracker,
)

__all__ = [
    "ActionType",
    "GameAction",
    "GameState",
    "Objective",
    "ObjectiveType",
    "Strategy",
    "StrategyOptimizer",
    "StrategyPerformanceSnapshot",
    "StrategyPerformanceTracker",
]
