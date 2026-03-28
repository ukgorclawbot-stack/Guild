"""
Ngrok Plugin Resilience Configuration - 3-Layer Configuration System

Three-layer configuration hierarchy:
1. Generic layer (ResilienceConfig defaults)
2. Environment-aware overrides (dev/staging/prod)
3. Ngrok-specific tuning
"""

from __future__ import annotations

import os
from enum import Enum
from dataclasses import dataclass
from typing import Optional
from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Environment for ngrok plugin."""

    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@dataclass
class NgrokResilienceConfig:
    """
    Ngrok-specific resilience configuration.

    Extends ResilienceConfig with ngrok tuning.
    """

    # Layer 1: Generic defaults (from ResilienceConfig)
    # timeout_seconds: float = 30.0
    # max_retries: int = 3
    # max_concurrent_operations: int = 3
    # circuit_breaker_threshold: int = 5
    # circuit_breaker_timeout: int = 60

    # Layer 2: Environment-aware overrides
    environment: Environment = Environment.PROD

    # Layer 3: Ngrok-specific tuning

    # Start tunnel configuration
    start_tunnel_timeout: float = 15.0
    start_tunnel_max_retries: int = 3

    # Stop tunnel configuration
    stop_tunnel_timeout: float = 10.0
    stop_tunnel_max_retries: int = 2

    # Restart tunnel configuration
    restart_tunnel_timeout: float = 20.0
    restart_tunnel_max_retries: int = 2

    # Get tunnel URL configuration
    get_tunnel_url_timeout: float = 5.0
    get_tunnel_url_max_retries: int = 2

    # Is running check configuration
    is_running_timeout: float = 5.0
    is_running_max_retries: int = 2

    # Circuit breaker settings (ngrok is critical)
    circuit_breaker_failure_threshold: int = 3
    circuit_breaker_success_threshold: int = 2
    circuit_breaker_timeout_seconds: int = 60


def create_resilience_config(
    environment: Environment = Environment.PROD,
) -> ResilienceConfig:
    """
    Factory function to create ResilienceConfig for ngrok plugin.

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
            circuit_breaker_threshold=3,
            circuit_breaker_timeout_seconds=30,
        )

    elif environment == Environment.STAGING:
        # Staging: balanced approach
        return ResilienceConfig(
            timeout_seconds=15.0,
            max_retries=3,
            circuit_breaker_threshold=3,
            circuit_breaker_timeout_seconds=60,
        )

    else:  # PROD
        # Production: patient, comprehensive retry (ngrok is critical)
        return ResilienceConfig(
            timeout_seconds=20.0,
            max_retries=3,
            circuit_breaker_threshold=3,
            circuit_breaker_timeout_seconds=120,
        )


def get_operation_timeout(
    operation: str, environment: Environment = Environment.PROD
) -> float:
    """
    Get timeout for specific ngrok operation.

    Supports environment variable overrides (e.g., NGROK_PLUGIN_START_TUNNEL_TIMEOUT).

    Args:
        operation: Operation type (start_tunnel, stop_tunnel, restart_tunnel, get_tunnel_url, is_running)
        environment: Environment (dev, staging, prod)

    Returns:
        Timeout in seconds
    """

    config = NgrokResilienceConfig(environment=environment)

    operation_timeouts = {
        "start_tunnel": config.start_tunnel_timeout,
        "stop_tunnel": config.stop_tunnel_timeout,
        "restart_tunnel": config.restart_tunnel_timeout,
        "get_tunnel_url": config.get_tunnel_url_timeout,
        "is_running": config.is_running_timeout,
    }

    # Get base timeout
    timeout = operation_timeouts.get(operation, 15.0)

    # Check for environment variable override
    env_var = f"NGROK_PLUGIN_{operation.upper()}_TIMEOUT"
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
    Get max retries for specific ngrok operation.

    Args:
        operation: Operation type
        environment: Environment

    Returns:
        Maximum number of retries
    """

    config = NgrokResilienceConfig(environment=environment)

    operation_retries = {
        "start_tunnel": config.start_tunnel_max_retries,
        "stop_tunnel": config.stop_tunnel_max_retries,
        "restart_tunnel": config.restart_tunnel_max_retries,
        "get_tunnel_url": config.get_tunnel_url_max_retries,
        "is_running": config.is_running_max_retries,
    }

    return operation_retries.get(operation, 2)
