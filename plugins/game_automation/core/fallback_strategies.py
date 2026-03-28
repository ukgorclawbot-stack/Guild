"""
Game Automation Fallback Strategies - Error Recovery

Implements recovery strategies for game automation failures:
- Safe game state defaults (neutral position, neutral actions)
- Movement cancellation on failure
- Trainer auto-recovery (graceful degradation)
- State capture fallback (cached/default state)
- Action execution fallback (no-op with logging)
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable
import logging

logger = logging.getLogger(__name__)


class GameAutomationFallbacks:
    """Fallback strategies for game automation operations."""

    # Fallback registry: error type -> fallback function
    FALLBACK_MAP: Dict[str, Callable[[Any], Any]] = {
        "game_not_running": lambda ctx: get_safe_game_state(),
        "state_capture_failed": lambda ctx: get_default_game_state(),
        "movement_timeout": lambda ctx: cancel_movement(ctx),
        "trainer_init_failed": lambda ctx: disable_trainer(ctx),
        "action_execution_failed": lambda ctx: log_and_continue(ctx),
    }

    @staticmethod
    def get_fallback(error_type: str) -> Optional[Callable]:
        """Get fallback function for error type."""
        return GameAutomationFallbacks.FALLBACK_MAP.get(error_type)

    @staticmethod
    def has_fallback(error_type: str) -> bool:
        """Check if fallback exists for error type."""
        return error_type in GameAutomationFallbacks.FALLBACK_MAP


def get_safe_game_state() -> Dict[str, Any]:
    """
    Return safe default game state when game is not running.

    This is used when the game process is unavailable.
    Represents a neutral, paused state.
    """
    return {
        "status": "unavailable",
        "game_running": False,
        "position": {"x": 0.0, "y": 0.0, "z": 0.0},
        "is_moving": False,
        "last_action": None,
        "environment": "unknown",
        "agents": [],
        "timestamp": 0,
    }


def get_default_game_state() -> Dict[str, Any]:
    """
    Return default game state when capture fails.

    Used as fallback when state capture times out or fails to parse.
    Represents last-known-good state (or neutral if unknown).
    """
    return {
        "status": "unknown",
        "game_running": True,  # Assume still running
        "position": {"x": 0.0, "y": 0.0, "z": 0.0},
        "is_moving": False,
        "last_action": None,
        "environment": "captured_failed",
        "agents": [],
        "timestamp": 0,
    }


def cancel_movement(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Cancel any in-progress movement on timeout.

    Returns result indicating movement was cancelled.
    """
    logger.warning("Movement timeout - cancelling in-progress movement")
    return {
        "success": False,
        "action": "movement_cancelled",
        "reason": "movement_timeout",
        "position": context.get("current_position", {"x": 0.0, "y": 0.0}),
    }


def disable_trainer(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Gracefully disable trainer on initialization failure.

    Returns result indicating trainer is disabled.
    """
    trainer_name = context.get("trainer_name", "unknown")
    logger.warning(f"Trainer initialization failed - disabling trainer: {trainer_name}")
    return {
        "success": False,
        "trainer": trainer_name,
        "status": "disabled",
        "reason": "initialization_failed",
    }


def log_and_continue(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Log action execution failure and continue with no-op.

    Used when action execution fails but game is still responsive.
    Returns success=False but allows continued operation.
    """
    action = context.get("action", "unknown")
    logger.warning(f"Action execution failed - continuing with no-op: {action}")
    return {
        "success": False,
        "action": action,
        "status": "failed_but_continuing",
        "reason": "action_execution_failed",
    }


def get_cached_state(cache: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Return cached game state from context.

    Falls back to default if cache is empty.
    """
    if cache and "state" in cache:
        logger.debug("Using cached game state as fallback")
        return cache["state"]

    logger.debug("Cache unavailable - using default game state")
    return get_default_game_state()


def safe_movement_default() -> Dict[str, Any]:
    """
    Safe default for movement operations.

    Used when movement cannot be attempted.
    """
    return {
        "success": False,
        "moved": False,
        "start_position": {"x": 0.0, "y": 0.0},
        "end_position": {"x": 0.0, "y": 0.0},
        "reason": "movement_unavailable",
    }


def safe_action_execution_default() -> Dict[str, Any]:
    """
    Safe default for action execution.

    Used when action cannot be executed.
    """
    return {
        "success": False,
        "executed": False,
        "action": None,
        "reason": "execution_unavailable",
    }


def safe_trainer_default(trainer_name: str) -> Dict[str, Any]:
    """
    Safe default for trainer operations.

    Used when trainer cannot be operated.
    """
    return {
        "success": False,
        "trainer": trainer_name,
        "status": "unavailable",
        "reason": "trainer_unavailable",
    }
