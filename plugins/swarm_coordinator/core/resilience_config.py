"""
Swarm Coordinator Resilience Configuration - 3-Layer Configuration System

Three-layer configuration hierarchy:
1. Generic layer (ResilienceConfig defaults)
2. Environment-aware overrides (dev/staging/prod)
3. Swarm coordinator-specific tuning
"""

from __future__ import annotations

import os
from enum import Enum
from dataclasses import dataclass
from typing import Optional
from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Environment for swarm coordinator."""

    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@dataclass
class SwarmCoordinatorResilienceConfig:
    """
    Swarm coordinator-specific resilience configuration.

    Extends ResilienceConfig with swarm coordinator tuning.
    """

    # Layer 1: Generic defaults (from ResilienceConfig)
    # timeout_seconds: float = 30.0
    # max_retries: int = 3
    # max_concurrent_operations: int = 3
    # circuit_breaker_threshold: int = 5
    # circuit_breaker_timeout: int = 60

    # Layer 2: Environment-aware overrides
    environment: Environment = Environment.PROD

    # Layer 3: Swarm coordinator-specific tuning

    # Create workflow configuration
    create_workflow_timeout: float = 30.0
    create_workflow_max_retries: int = 2

    # Execute workflow configuration
    execute_workflow_timeout: float = 60.0
    execute_workflow_max_retries: int = 1

    # List workflows configuration
    list_workflows_timeout: float = 15.0
    list_workflows_max_retries: int = 2

    # Health check configuration
    health_timeout: float = 10.0
    health_max_retries: int = 2

    # Circuit breaker settings (orchestration is critical)
    circuit_breaker_failure_threshold: int = 3
    circuit_breaker_success_threshold: int = 2
    circuit_breaker_timeout_seconds: int = 60


def create_resilience_config(
    environment: Environment = Environment.PROD,
) -> ResilienceConfig:
    """
    Factory function to create ResilienceConfig for swarm coordinator.

    Args:
        environment: Environment (dev, staging, prod)

    Returns:
        Configured ResilienceConfig instance
    """

    if environment == Environment.DEV:
        # Development: fail fast for quick feedback
        return ResilienceConfig(
            timeout_seconds=20.0,
            max_retries=1,
            circuit_breaker_threshold=3,
            circuit_breaker_timeout_seconds=30,
        )

    elif environment == Environment.STAGING:
        # Staging: balanced approach
        return ResilienceConfig(
            timeout_seconds=30.0,
            max_retries=2,
            circuit_breaker_threshold=3,
            circuit_breaker_timeout_seconds=60,
        )

    else:  # PROD
        # Production: patient, comprehensive retry (orchestration is critical)
        return ResilienceConfig(
            timeout_seconds=45.0,
            max_retries=2,
            circuit_breaker_threshold=3,
            circuit_breaker_timeout_seconds=120,
        )


def get_operation_timeout(
    operation: str, environment: Environment = Environment.PROD
) -> float:
    """
    Get timeout for specific swarm coordinator operation.

    Supports environment variable overrides (e.g., SWARM_COORDINATOR_CREATE_WORKFLOW_TIMEOUT).

    Args:
        operation: Operation type (create_workflow, execute_workflow, list_workflows, health)
        environment: Environment (dev, staging, prod)

    Returns:
        Timeout in seconds
    """

    config = SwarmCoordinatorResilienceConfig(environment=environment)

    operation_timeouts = {
        "create_workflow": config.create_workflow_timeout,
        "execute_workflow": config.execute_workflow_timeout,
        "list_workflows": config.list_workflows_timeout,
        "health": config.health_timeout,
    }

    # Get base timeout
    timeout = operation_timeouts.get(operation, 30.0)

    # Check for environment variable override
    env_var = f"SWARM_COORDINATOR_{operation.upper()}_TIMEOUT"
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
    Get max retries for specific swarm coordinator operation.

    Args:
        operation: Operation type
        environment: Environment

    Returns:
        Maximum number of retries
    """

    config = SwarmCoordinatorResilienceConfig(environment=environment)

    operation_retries = {
        "create_workflow": config.create_workflow_max_retries,
        "execute_workflow": config.execute_workflow_max_retries,
        "list_workflows": config.list_workflows_max_retries,
        "health": config.health_max_retries,
    }

    return operation_retries.get(operation, 1)
