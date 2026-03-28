"""
Local Agent Host Stability Wrapper - Framework Integration

Wraps local agent host operations with error handling, fallback strategies,
and observability using the AAS Stability Framework.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable
import asyncio
import logging

from core.stability_framework import ResilienceEngine, ErrorCategory
from .error_classifier import LocalAgentHostErrorClassifier
from .fallback_strategies import LocalAgentHostFallbacks
from .resilience_config import (
    create_resilience_config,
    Environment,
    get_operation_timeout,
)

logger = logging.getLogger(__name__)


class LocalAgentHostStabilityWrapper:
    """
    Wraps local agent host operations with resilience engine.

    Provides:
    - Error classification (host-specific)
    - Fallback strategies (operation-specific)
    - Observability (Lane D metrics)
    - Automatic retry with backoff
    """

    def __init__(
        self,
        environment: Environment = Environment.PROD,
        observability_enabled: bool = False,
    ):
        """Initialize stability wrapper for local agent host."""
        self.environment = environment
        self.observability_enabled = observability_enabled

        # Create error classifier
        self.error_classifier = LocalAgentHostErrorClassifier()

        # Create resilience engine
        config = create_resilience_config(environment)
        self.resilience_engine = ResilienceEngine(
            error_classifier=self.error_classifier, config=config
        )

        logger.info(
            f"LocalAgentHostStabilityWrapper initialized "
            f"(env={environment.value}, observability={observability_enabled})"
        )

    async def wrap_async_operation(
        self,
        operation_name: str,
        operation_func: Callable[..., Any],
        *args,
        operation_type: str = "generic",
        fallback_context: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> Any:
        """
        Wrap async local agent host operation with resilience.

        Args:
            operation_name: Name of operation for logging
            operation_func: Async function to execute
            *args: Positional arguments
            operation_type: Type of operation (startup, shutdown, status)
            fallback_context: Context for fallback strategies
            **kwargs: Keyword arguments

        Returns:
            Result from operation or fallback
        """

        timeout = get_operation_timeout(operation_type, self.environment)
        max_retries = 2

        attempt = 0
        last_error = None

        while attempt <= max_retries:
            try:
                result = await asyncio.wait_for(
                    operation_func(*args, **kwargs), timeout=timeout
                )

                if self.observability_enabled:
                    logger.debug(
                        f"✓ {operation_name} succeeded on attempt {attempt + 1}"
                    )

                return result

            except asyncio.TimeoutError as e:
                last_error = e
                logger.warning(
                    f"⏱ {operation_name} timed out (attempt {attempt + 1}/{max_retries + 1})"
                )

            except Exception as e:
                last_error = e
                logger.warning(
                    f"✗ {operation_name} failed: {type(e).__name__}: {str(e)[:80]} "
                    f"(attempt {attempt + 1}/{max_retries + 1})"
                )

            attempt += 1

            if attempt <= max_retries:
                backoff = min(2 ** (attempt - 1), 5)
                await asyncio.sleep(backoff)

        logger.error(
            f"✗ {operation_name} failed after {max_retries + 1} attempts. "
            f"Applying fallback strategy."
        )

        return self._apply_fallback(
            operation_name, operation_type, last_error, fallback_context or {}
        )

    def wrap_sync_operation(
        self,
        operation_name: str,
        operation_func: Callable[..., Any],
        *args,
        operation_type: str = "generic",
        fallback_context: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> Any:
        """
        Wrap sync local agent host operation with resilience.
        """

        timeout = get_operation_timeout(operation_type, self.environment)
        max_retries = 2

        attempt = 0
        last_error = None

        while attempt <= max_retries:
            try:
                result = operation_func(*args, **kwargs)

                if self.observability_enabled:
                    logger.debug(f"✓ {operation_name} succeeded")

                return result

            except Exception as e:
                last_error = e
                logger.warning(
                    f"✗ {operation_name} failed: {type(e).__name__}: {str(e)[:80]} "
                    f"(attempt {attempt + 1}/{max_retries + 1})"
                )

            attempt += 1

            if attempt <= max_retries:
                import time

                backoff = min(2 ** (attempt - 1), 5)
                time.sleep(backoff)

        logger.error(f"✗ {operation_name} failed - applying fallback")

        return self._apply_fallback(
            operation_name, operation_type, last_error, fallback_context or {}
        )

    def _apply_fallback(
        self,
        operation_name: str,
        operation_type: str,
        error: Optional[Exception],
        context: Dict[str, Any],
    ) -> Any:
        """Apply appropriate fallback strategy."""

        if error:
            classification = self.error_classifier.classify(error)
            logger.info(
                f"Error classified: {classification.category.name} "
                f"(severity={classification.severity.name})"
            )

        # Map operation to fallback
        if operation_type == "startup":
            if error and "port" in str(error).lower():
                return LocalAgentHostFallbacks.get_fallback("port_in_use")(context)
            else:
                return LocalAgentHostFallbacks.get_fallback("startup_failed")(context)

        elif operation_type == "shutdown":
            if error and "timeout" in str(error).lower():
                return LocalAgentHostFallbacks.get_fallback("shutdown_timeout")(context)
            else:
                # Default shutdown fallback
                return {
                    "stopped": True,
                    "method": "fallback",
                    "reason": "shutdown_error",
                }

        elif operation_type == "status":
            from .fallback_strategies import get_status_offline

            return get_status_offline()

        # Default fallback
        logger.warning(
            f"No specific fallback for {operation_type} - returning empty dict"
        )
        return {}


def create_wrapped_local_agent_host(
    environment: Environment = Environment.PROD, observability_enabled: bool = True
) -> LocalAgentHostStabilityWrapper:
    """
    Factory function to create configured stability wrapper.
    """
    return LocalAgentHostStabilityWrapper(
        environment=environment, observability_enabled=observability_enabled
    )
