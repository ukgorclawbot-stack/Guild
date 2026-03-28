"""
Home Server Resilience Configuration - 3-Layer Configuration System

Three-layer configuration hierarchy:
1. Generic layer (ResilienceConfig defaults)
2. Environment-aware overrides (dev/staging/prod)
3. Home server-specific tuning
"""

from __future__ import annotations

import os
from enum import Enum
from dataclasses import dataclass
from typing import Optional
from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Environment for home server."""

    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@dataclass
class HomeServerResilienceConfig:
    """
    Home server-specific resilience configuration.

    Extends ResilienceConfig with home server tuning.
    """

    # Layer 1: Generic defaults (from ResilienceConfig)
    # timeout_seconds: float = 30.0
    # max_retries: int = 3
    # max_concurrent_operations: int = 3
    # circuit_breaker_threshold: int = 5
    # circuit_breaker_timeout: int = 60

    # Layer 2: Environment-aware overrides
    environment: Environment = Environment.PROD

    # Layer 3: Home server-specific tuning

    # Get stats configuration
    get_stats_timeout: float = 10.0
    get_stats_max_retries: int = 1

    # Check health configuration
    check_health_timeout: float = 15.0
    check_health_max_retries: int = 1

    # Execute capability configuration
    execute_capability_timeout: float = 30.0
    execute_capability_max_retries: int = 1

    # Circuit breaker settings (system operations are fast)
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_success_threshold: int = 2
    circuit_breaker_timeout_seconds: int = 60


def create_resilience_config(
    environment: Environment = Environment.PROD,
) -> ResilienceConfig:
    """
    Factory function to create ResilienceConfig for home server.

    Args:
        environment: Environment (dev, staging, prod)

    Returns:
        Configured ResilienceConfig instance
    """

    if environment == Environment.DEV:
        # Development: fail fast for quick feedback
        return ResilienceConfig(
            timeout_seconds=10.0,
            max_retries=1,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=30,
        )

    elif environment == Environment.STAGING:
        # Staging: balanced approach
        return ResilienceConfig(
            timeout_seconds=15.0,
            max_retries=1,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=60,
        )

    else:  # PROD
        # Production: patient, comprehensive retry
        return ResilienceConfig(
            timeout_seconds=20.0,
            max_retries=1,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=120,
        )


def get_operation_timeout(
    operation: str, environment: Environment = Environment.PROD
) -> float:
    """
    Get timeout for specific home server operation.

    Supports environment variable overrides (e.g., HOME_SERVER_GET_STATS_TIMEOUT).

    Args:
        operation: Operation type (get_stats, check_health, execute_capability_impl)
        environment: Environment (dev, staging, prod)

    Returns:
        Timeout in seconds
    """

    config = HomeServerResilienceConfig(environment=environment)

    operation_timeouts = {
        "get_stats": config.get_stats_timeout,
        "check_health": config.check_health_timeout,
        "execute_capability_impl": config.execute_capability_timeout,
    }

    # Get base timeout
    timeout = operation_timeouts.get(operation, 15.0)

    # Check for environment variable override
    env_var = f"HOME_SERVER_{operation.upper()}_TIMEOUT"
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
    Get max retries for specific home server operation.

    Args:
        operation: Operation type
        environment: Environment

    Returns:
        Maximum number of retries
    """

    config = HomeServerResilienceConfig(environment=environment)

    operation_retries = {
        "get_stats": config.get_stats_max_retries,
        "check_health": config.check_health_max_retries,
        "execute_capability_impl": config.execute_capability_max_retries,
    }

    return operation_retries.get(operation, 1)
