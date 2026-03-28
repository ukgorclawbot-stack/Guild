"""
Game Automation Resilience Configuration - 3-Layer Configuration System

Three-layer configuration hierarchy:
1. Generic layer (ResilienceConfig defaults)
2. Environment-aware overrides (dev/staging/prod)
3. Game automation-specific tuning
"""

from __future__ import annotations

from enum import Enum
from dataclasses import dataclass
from typing import Optional
from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Environment for game automation."""

    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@dataclass
class GameAutomationResilienceConfig:
    """
    Game automation-specific resilience configuration.

    Extends ResilienceConfig with game automation tuning.
    """

    # Layer 1: Generic defaults (from ResilienceConfig)
    # timeout_seconds: float = 30.0
    # max_retries: int = 3
    # max_concurrent_operations: int = 3
    # circuit_breaker_threshold: int = 5
    # circuit_breaker_timeout: int = 60

    # Layer 2: Environment-aware overrides
    environment: Environment = Environment.PROD

    # Layer 3: Game automation-specific tuning

    # State capture configuration
    state_capture_timeout: float = 20.0  # Game state is fast (local)
    state_capture_max_retries: int = 2

    # Movement/locomotion configuration
    movement_timeout: float = 45.0  # Game movement may be slow
    movement_max_retries: int = 3
    movement_concurrent_limit: int = 1  # Single movement at a time

    # Trainer configuration
    trainer_init_timeout: float = 30.0
    trainer_init_max_retries: int = 2
    trainer_concurrent_limit: int = 1  # Single trainer at a time

    # Action execution configuration
    action_execution_timeout: float = 15.0
    action_execution_max_retries: int = 2
    action_execution_concurrent_limit: int = 5

    # Screenshot/capture configuration
    screenshot_timeout: float = 10.0
    screenshot_max_retries: int = 2

    # Circuit breaker settings (game-specific)
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_success_threshold: int = 2
    circuit_breaker_timeout_seconds: int = 60

    # Game process monitoring
    game_process_check_interval: float = 5.0
    game_process_restart_on_failure: bool = True


def create_resilience_config(
    environment: Environment = Environment.PROD,
) -> ResilienceConfig:
    """
    Factory function to create ResilienceConfig for game automation.

    Args:
        environment: Environment (dev, staging, prod)

    Returns:
        Configured ResilienceConfig instance
    """

    if environment == Environment.DEV:
        # Development: fail fast for quick feedback
        return ResilienceConfig(
            timeout_seconds=15.0,
            max_retries=2,
            circuit_breaker_threshold=3,
            circuit_breaker_timeout_seconds=30,
        )

    elif environment == Environment.STAGING:
        # Staging: balanced approach
        return ResilienceConfig(
            timeout_seconds=30.0,
            max_retries=3,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=60,
        )

    else:  # PROD
        # Production: patient, comprehensive retry
        return ResilienceConfig(
            timeout_seconds=45.0,
            max_retries=4,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=120,
        )


def get_operation_timeout(
    operation: str, environment: Environment = Environment.PROD
) -> float:
    """
    Get timeout for specific game automation operation.

    Args:
        operation: Operation type (state_capture, movement, trainer, action, screenshot)
        environment: Environment (dev, staging, prod)

    Returns:
        Timeout in seconds
    """

    config = GameAutomationResilienceConfig(environment=environment)

    operation_timeouts = {
        "state_capture": config.state_capture_timeout,
        "movement": config.movement_timeout,
        "trainer": config.trainer_init_timeout,
        "action": config.action_execution_timeout,
        "screenshot": config.screenshot_timeout,
    }

    return operation_timeouts.get(operation, 30.0)


def get_operation_max_retries(
    operation: str, environment: Environment = Environment.PROD
) -> int:
    """
    Get max retries for specific game automation operation.

    Args:
        operation: Operation type
        environment: Environment

    Returns:
        Maximum number of retries
    """

    config = GameAutomationResilienceConfig(environment=environment)

    operation_retries = {
        "state_capture": config.state_capture_max_retries,
        "movement": config.movement_max_retries,
        "trainer": config.trainer_init_max_retries,
        "action": config.action_execution_max_retries,
        "screenshot": config.screenshot_max_retries,
    }

    return operation_retries.get(operation, 2)
