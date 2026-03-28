"""
Home Server Stability Wrapper - Framework Integration

Wraps home server operations with error handling, fallback strategies,
and observability using the AAS Stability Framework.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable
import asyncio
import logging

from core.stability_framework import (
    ResilienceEngine,
    ErrorClassification,
    ErrorCategory,
)
from .error_classifier import HomeServerErrorClassifier
from .fallback_strategies import HomeServerFallbacks
from .resilience_config import (
    create_resilience_config,
    Environment,
    get_operation_timeout,
)

logger = logging.getLogger(__name__)


class HomeServerStabilityWrapper:
    """
    Wraps home server operations with resilience engine.

    Provides:
    - Error classification (domain-specific)
    - Fallback strategies (operation-specific)
    - Observability (Lane D metrics)
    - Automatic retry with backoff
    """

    def __init__(
        self,
        environment: Environment = Environment.PROD,
        observability_enabled: bool = False,
    ):
        """Initialize stability wrapper for home server."""
        self.environment = environment
        self.observability_enabled = observability_enabled

        # Create error classifier
        self.error_classifier = HomeServerErrorClassifier()

        # Create resilience engine
        config = create_resilience_config(environment)
        self.resilience_engine = ResilienceEngine(
            error_classifier=self.error_classifier, config=config
        )

        logger.info(
            f"HomeServerStabilityWrapper initialized "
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
        Wrap async home server operation with resilience.

        Args:
            operation_name: Name of operation for logging
            operation_func: Async function to execute
            *args: Positional arguments for operation_func
            operation_type: Type of operation for timeout/retry lookup
            fallback_context: Context for fallback strategies
            **kwargs: Keyword arguments for operation_func

        Returns:
            Result from operation or fallback
        """

        timeout = get_operation_timeout(operation_type, self.environment)
        max_retries = 3  # Default, can be overridden per operation

        attempt = 0
        last_error = None

        while attempt <= max_retries:
            try:
                # Execute with timeout
                result = await asyncio.wait_for(
                    operation_func(*args, **kwargs), timeout=timeout
                )

                # Log success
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
                    f"✗ {operation_name} failed: {type(e).__name__}: {str(e)[:100]} "
                    f"(attempt {attempt + 1}/{max_retries + 1})"
                )

            attempt += 1

            # Exponential backoff before retry
            if attempt <= max_retries:
                backoff_seconds = min(2 ** (attempt - 1), 10)
                await asyncio.sleep(backoff_seconds)

        # All retries exhausted - try fallback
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
        Wrap sync home server operation with resilience.

        Args:
            operation_name: Name of operation for logging
            operation_func: Sync function to execute
            *args: Positional arguments
            operation_type: Type of operation for timeout/retry lookup
            fallback_context: Context for fallback strategies
            **kwargs: Keyword arguments

        Returns:
            Result from operation or fallback
        """

        timeout = get_operation_timeout(operation_type, self.environment)
        max_retries = 3

        attempt = 0
        last_error = None

        while attempt <= max_retries:
            try:
                result = operation_func(*args, **kwargs)

                if self.observability_enabled:
                    logger.debug(
                        f"✓ {operation_name} succeeded on attempt {attempt + 1}"
                    )

                return result

            except Exception as e:
                last_error = e
                logger.warning(
                    f"✗ {operation_name} failed: {type(e).__name__}: {str(e)[:100]} "
                    f"(attempt {attempt + 1}/{max_retries + 1})"
                )

            attempt += 1

            # Exponential backoff
            if attempt <= max_retries:
                backoff_seconds = min(2 ** (attempt - 1), 10)
                import time

                time.sleep(backoff_seconds)

        # All retries exhausted - apply fallback
        logger.error(
            f"✗ {operation_name} failed after {max_retries + 1} attempts. "
            f"Applying fallback strategy."
        )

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
        """
        Apply appropriate fallback strategy for operation.
        """

        # Classify the error
        if error:
            classification = self.error_classifier.classify(error)
            logger.info(
                f"Error classified: {classification.category.name} "
                f"(severity={classification.severity.name}, "
                f"transient={classification.is_transient})"
            )

        # Map operation type to fallback key
        fallback_key = f"{operation_type}_failed"

        # Try to get operation-specific fallback
        fallback_func = HomeServerFallbacks.get_fallback(fallback_key)

        if fallback_func:
            logger.info(f"Applying fallback for {fallback_key}")
            return fallback_func(context)

        # Default fallbacks
        if operation_type == "device_control":
            from .fallback_strategies import safe_device_control_default

            return safe_device_control_default()

        elif operation_type == "automation_trigger":
            from .fallback_strategies import safe_automation_trigger_default

            return safe_automation_trigger_default()

        elif operation_type == "state_query":
            from .fallback_strategies import safe_state_query_default

            return safe_state_query_default()

        elif operation_type == "entity_update":
            from .fallback_strategies import safe_entity_update_default

            return safe_entity_update_default()

        else:
            # Generic fallback
            logger.warning(
                f"No specific fallback for {operation_type} - returning None"
            )
            return None


def create_wrapped_home_server(
    environment: Environment = Environment.PROD, observability_enabled: bool = True
) -> HomeServerStabilityWrapper:
    """
    Factory function to create configured stability wrapper.

    Args:
        environment: Environment (dev, staging, prod)
        observability_enabled: Enable Lane D observability

    Returns:
        Configured HomeServerStabilityWrapper
    """
    return HomeServerStabilityWrapper(
        environment=environment, observability_enabled=observability_enabled
    )
