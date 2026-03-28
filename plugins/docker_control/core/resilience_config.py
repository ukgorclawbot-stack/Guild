"""
Docker Control Resilience Configuration - 3-Layer Configuration System

Three-layer configuration hierarchy:
1. Generic layer (ResilienceConfig defaults)
2. Environment-aware overrides (dev/staging/prod)
3. Docker control-specific tuning
"""

from __future__ import annotations

import os
from enum import Enum
from dataclasses import dataclass
from typing import Optional
from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Environment for docker control."""

    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@dataclass
class DockerControlResilienceConfig:
    """
    Docker control-specific resilience configuration.

    Extends ResilienceConfig with docker control tuning.
    """

    # Layer 1: Generic defaults (from ResilienceConfig)
    # timeout_seconds: float = 30.0
    # max_retries: int = 3
    # max_concurrent_operations: int = 3
    # circuit_breaker_threshold: int = 5
    # circuit_breaker_timeout: int = 60

    # Layer 2: Environment-aware overrides
    environment: Environment = Environment.PROD

    # Layer 3: Docker control-specific tuning

    # Status check configuration
    status_timeout: float = 10.0
    status_max_retries: int = 3

    # Process list configuration
    ps_timeout: float = 15.0
    ps_max_retries: int = 3

    # Logs retrieval configuration
    logs_timeout: float = 30.0
    logs_max_retries: int = 2

    # Images list configuration
    images_timeout: float = 20.0
    images_max_retries: int = 2

    # Inspect configuration
    inspect_timeout: float = 20.0
    inspect_max_retries: int = 2

    # Command execution configuration
    exec_command_timeout: float = 60.0
    exec_command_max_retries: int = 2

    # Statistics configuration
    stats_timeout: float = 20.0
    stats_max_retries: int = 2

    # Compose up configuration
    compose_up_timeout: float = 45.0
    compose_up_max_retries: int = 2

    # Compose down configuration
    compose_down_timeout: float = 30.0
    compose_down_max_retries: int = 2

    # Compose logs configuration
    compose_logs_timeout: float = 30.0
    compose_logs_max_retries: int = 2

    # Compose build configuration
    compose_build_timeout: float = 300.0
    compose_build_max_retries: int = 2

    # Compose pull configuration
    compose_pull_timeout: float = 60.0
    compose_pull_max_retries: int = 2

    # Circuit breaker settings (docker-specific)
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_success_threshold: int = 2
    circuit_breaker_timeout_seconds: int = 60


def create_resilience_config(
    environment: Environment = Environment.PROD,
) -> ResilienceConfig:
    """
    Factory function to create ResilienceConfig for docker control.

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
            max_retries=3,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=120,
        )


def get_operation_timeout(
    operation: str, environment: Environment = Environment.PROD
) -> float:
    """
    Get timeout for specific docker control operation.

    Supports environment variable overrides (e.g., DOCKER_CONTROL_EXEC_TIMEOUT).

    Args:
        operation: Operation type (status, ps, logs, images, inspect, exec_command, stats, compose_up, compose_down, compose_logs, compose_build, compose_pull)
        environment: Environment (dev, staging, prod)

    Returns:
        Timeout in seconds
    """

    config = DockerControlResilienceConfig(environment=environment)

    operation_timeouts = {
        "status": config.status_timeout,
        "ps": config.ps_timeout,
        "logs": config.logs_timeout,
        "images": config.images_timeout,
        "inspect": config.inspect_timeout,
        "exec_command": config.exec_command_timeout,
        "stats": config.stats_timeout,
        "compose_up": config.compose_up_timeout,
        "compose_down": config.compose_down_timeout,
        "compose_logs": config.compose_logs_timeout,
        "compose_build": config.compose_build_timeout,
        "compose_pull": config.compose_pull_timeout,
    }

    # Get base timeout
    timeout = operation_timeouts.get(operation, 20.0)

    # Check for environment variable override
    env_var = f"DOCKER_CONTROL_{operation.upper()}_TIMEOUT"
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
    Get max retries for specific docker control operation.

    Args:
        operation: Operation type
        environment: Environment

    Returns:
        Maximum number of retries
    """

    config = DockerControlResilienceConfig(environment=environment)

    operation_retries = {
        "status": config.status_max_retries,
        "ps": config.ps_max_retries,
        "logs": config.logs_max_retries,
        "images": config.images_max_retries,
        "inspect": config.inspect_max_retries,
        "exec_command": config.exec_command_max_retries,
        "stats": config.stats_max_retries,
        "compose_up": config.compose_up_max_retries,
        "compose_down": config.compose_down_max_retries,
        "compose_logs": config.compose_logs_max_retries,
        "compose_build": config.compose_build_max_retries,
        "compose_pull": config.compose_pull_max_retries,
    }

    return operation_retries.get(operation, 2)
