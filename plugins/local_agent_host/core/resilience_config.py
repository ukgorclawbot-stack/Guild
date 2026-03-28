"""
Local Agent Host Resilience Configuration - 3-Layer Configuration

Environment-aware configuration for local agent host:
- Dev: Fail fast, short startup timeout
- Staging: Balanced reliability
- Prod: Patient, comprehensive retries
"""

from __future__ import annotations

from enum import Enum
from dataclasses import dataclass
from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Environment for local agent host."""

    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@dataclass
class LocalAgentHostResilienceConfig:
    """Local agent host-specific resilience configuration."""

    environment: Environment = Environment.PROD

    # Startup configuration
    startup_timeout: float = 10.0
    startup_max_retries: int = 2

    # Shutdown configuration
    shutdown_timeout: float = 5.0
    shutdown_max_retries: int = 1

    # Status check configuration
    status_check_timeout: float = 5.0

    # Port binding configuration
    port_bind_timeout: float = 5.0
    port_bind_max_retries: int = 3

    # Circuit breaker for server health
    circuit_breaker_failure_threshold: int = 3
    circuit_breaker_timeout_seconds: int = 60


def create_resilience_config(
    environment: Environment = Environment.PROD,
) -> ResilienceConfig:
    """
    Factory function to create ResilienceConfig for local agent host.

    Args:
        environment: Environment (dev, staging, prod)

    Returns:
        Configured ResilienceConfig instance
    """

    if environment == Environment.DEV:
        # Development: fail fast
        return ResilienceConfig(
            timeout_seconds=5.0,
            max_retries=1,
            circuit_breaker_threshold=2,
            circuit_breaker_timeout_seconds=30,
        )

    elif environment == Environment.STAGING:
        # Staging: balanced
        return ResilienceConfig(
            timeout_seconds=10.0,
            max_retries=2,
            circuit_breaker_threshold=3,
            circuit_breaker_timeout_seconds=60,
        )

    else:  # PROD
        # Production: patient
        return ResilienceConfig(
            timeout_seconds=15.0,
            max_retries=3,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=120,
        )


def get_operation_timeout(
    operation: str, environment: Environment = Environment.PROD
) -> float:
    """
    Get timeout for specific local agent host operation.
    """
    config = LocalAgentHostResilienceConfig(environment=environment)

    timeouts = {
        "startup": config.startup_timeout,
        "shutdown": config.shutdown_timeout,
        "status": config.status_check_timeout,
        "port_bind": config.port_bind_timeout,
    }

    return timeouts.get(operation, 10.0)
