"""
Go2rtc Resilience Configuration - 3-Layer Configuration System

Three-layer configuration hierarchy:
1. Generic layer (ResilienceConfig defaults)
2. Environment-aware overrides (dev/staging/prod)
3. Go2rtc-specific tuning
"""

from __future__ import annotations

import os
from enum import Enum
from dataclasses import dataclass
from typing import Optional
from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Environment for go2rtc."""

    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@dataclass
class Go2rtcResilienceConfig:
    """
    Go2rtc-specific resilience configuration.

    Extends ResilienceConfig with go2rtc tuning.
    """

    # Layer 1: Generic defaults (from ResilienceConfig)
    # timeout_seconds: float = 30.0
    # max_retries: int = 3
    # max_concurrent_operations: int = 3
    # circuit_breaker_threshold: int = 5
    # circuit_breaker_timeout: int = 60

    # Layer 2: Environment-aware overrides
    environment: Environment = Environment.PROD

    # Layer 3: Go2rtc-specific tuning

    # List streams configuration
    list_streams_timeout: float = 15.0
    list_streams_max_retries: int = 2

    # Start stream configuration
    start_stream_timeout: float = 30.0
    start_stream_max_retries: int = 1

    # Stop stream configuration
    stop_stream_timeout: float = 10.0
    stop_stream_max_retries: int = 1

    # Stream status configuration
    stream_status_timeout: float = 10.0
    stream_status_max_retries: int = 2

    # Call endpoint configuration
    call_endpoint_timeout: float = 20.0
    call_endpoint_max_retries: int = 1

    # Request configuration
    request_timeout: float = 20.0
    request_max_retries: int = 1

    # Circuit breaker settings (streaming is critical)
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_success_threshold: int = 2
    circuit_breaker_timeout_seconds: int = 60


def create_resilience_config(
    environment: Environment = Environment.PROD,
) -> ResilienceConfig:
    """
    Factory function to create ResilienceConfig for go2rtc.

    Args:
        environment: Environment (dev, staging, prod)

    Returns:
        Configured ResilienceConfig instance
    """

    if environment == Environment.DEV:
        # Development: fail fast for quick feedback
        return ResilienceConfig(
            timeout_seconds=15.0,
            max_retries=1,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=30,
        )

    elif environment == Environment.STAGING:
        # Staging: balanced approach
        return ResilienceConfig(
            timeout_seconds=25.0,
            max_retries=2,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=60,
        )

    else:  # PROD
        # Production: patient, comprehensive retry
        return ResilienceConfig(
            timeout_seconds=35.0,
            max_retries=2,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=120,
        )


def get_operation_timeout(
    operation: str, environment: Environment = Environment.PROD
) -> float:
    """
    Get timeout for specific go2rtc operation.

    Supports environment variable overrides (e.g., GO2RTC_START_STREAM_TIMEOUT).

    Args:
        operation: Operation type (list_streams, start_stream, stop_stream, stream_status, _call_endpoint, _request)
        environment: Environment (dev, staging, prod)

    Returns:
        Timeout in seconds
    """

    config = Go2rtcResilienceConfig(environment=environment)

    operation_timeouts = {
        "list_streams": config.list_streams_timeout,
        "start_stream": config.start_stream_timeout,
        "stop_stream": config.stop_stream_timeout,
        "stream_status": config.stream_status_timeout,
        "_call_endpoint": config.call_endpoint_timeout,
        "_request": config.request_timeout,
    }

    # Get base timeout
    timeout = operation_timeouts.get(operation, 20.0)

    # Check for environment variable override
    env_var = f"GO2RTC_{operation.upper()}_TIMEOUT"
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
    Get max retries for specific go2rtc operation.

    Args:
        operation: Operation type
        environment: Environment

    Returns:
        Maximum number of retries
    """

    config = Go2rtcResilienceConfig(environment=environment)

    operation_retries = {
        "list_streams": config.list_streams_max_retries,
        "start_stream": config.start_stream_max_retries,
        "stop_stream": config.stop_stream_max_retries,
        "stream_status": config.stream_status_max_retries,
        "_call_endpoint": config.call_endpoint_max_retries,
        "_request": config.request_max_retries,
    }

    return operation_retries.get(operation, 1)
