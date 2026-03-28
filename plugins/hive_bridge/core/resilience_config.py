"""
Hive Bridge Resilience Configuration - 3-Layer Configuration System

Three-layer configuration hierarchy:
1. Generic layer (ResilienceConfig defaults)
2. Environment-aware overrides (dev/staging/prod)
3. Hive bridge-specific tuning
"""

from __future__ import annotations

import os
from enum import Enum
from dataclasses import dataclass
from typing import Optional
from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Environment for hive bridge."""

    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@dataclass
class HiveBridgeResilienceConfig:
    """
    Hive bridge-specific resilience configuration.

    Extends ResilienceConfig with hive bridge tuning.
    """

    # Layer 1: Generic defaults (from ResilienceConfig)
    # timeout_seconds: float = 30.0
    # max_retries: int = 3
    # max_concurrent_operations: int = 3
    # circuit_breaker_threshold: int = 5
    # circuit_breaker_timeout: int = 60

    # Layer 2: Environment-aware overrides
    environment: Environment = Environment.PROD

    # Layer 3: Hive bridge-specific tuning

    # Status check configuration
    status_timeout: float = 5.0
    status_max_retries: int = 2

    # Announce configuration
    announce_timeout: float = 10.0
    announce_max_retries: int = 2

    # Collect hives configuration
    collect_hives_timeout: float = 20.0
    collect_hives_max_retries: int = 2

    # Commands configuration
    commands_timeout: float = 10.0
    commands_max_retries: int = 2

    # Circuit breaker settings
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_success_threshold: int = 2
    circuit_breaker_timeout_seconds: int = 60


def create_resilience_config(
    environment: Environment = Environment.PROD,
) -> ResilienceConfig:
    """
    Factory function to create ResilienceConfig for hive bridge.

    Args:
        environment: Environment (dev, staging, prod)

    Returns:
        Configured ResilienceConfig instance
    """

    if environment == Environment.DEV:
        # Development: fail fast for quick feedback
        return ResilienceConfig(
            timeout_seconds=10.0,
            max_retries=2,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=30,
        )

    elif environment == Environment.STAGING:
        # Staging: balanced approach
        return ResilienceConfig(
            timeout_seconds=15.0,
            max_retries=2,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=60,
        )

    else:  # PROD
        # Production: patient, comprehensive retry
        return ResilienceConfig(
            timeout_seconds=20.0,
            max_retries=2,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=120,
        )


def get_operation_timeout(
    operation: str, environment: Environment = Environment.PROD
) -> float:
    """
    Get timeout for specific hive bridge operation.

    Supports environment variable overrides (e.g., HIVE_BRIDGE_STATUS_TIMEOUT).

    Args:
        operation: Operation type (status, announce, _collect_hives, commands)
        environment: Environment (dev, staging, prod)

    Returns:
        Timeout in seconds
    """

    config = HiveBridgeResilienceConfig(environment=environment)

    operation_timeouts = {
        "status": config.status_timeout,
        "announce": config.announce_timeout,
        "_collect_hives": config.collect_hives_timeout,
        "commands": config.commands_timeout,
    }

    # Get base timeout
    timeout = operation_timeouts.get(operation, 10.0)

    # Check for environment variable override
    env_var = f"HIVE_BRIDGE_{operation.upper()}_TIMEOUT"
    if env_var in os.environ:
        try:
            return float(os.environ[env_var])
        except ValueError:
            pass

    return timeout


def get_operation_max_retries(
    operation: str, environment: Environment = Environment.PROD
) -> int:
    """
    Get max retries for specific hive bridge operation.

    Args:
        operation: Operation type
        environment: Environment

    Returns:
        Maximum number of retries
    """

    config = HiveBridgeResilienceConfig(environment=environment)

    operation_retries = {
        "status": config.status_max_retries,
        "announce": config.announce_max_retries,
        "_collect_hives": config.collect_hives_max_retries,
        "commands": config.commands_max_retries,
    }

    return operation_retries.get(operation, 2)
