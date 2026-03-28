"""Stability wrapper for myfortress_service_adapter plugin."""

from enum import Enum
from typing import Any, Callable, Optional
import functools


class ErrorCategory(Enum):
    """Error categories for stability."""

    NETWORK = "network"
    TIMEOUT = "timeout"
    MISSING_DEPENDENCY = "missing_dependency"
    CONFIGURATION_ERROR = "configuration_error"
    UNEXPECTED_ANSWER = "unexpected_answer"
    AUTHENTICATION = "authentication"


class Severity(Enum):
    """Error severity levels."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class StabilityError(Exception):
    """Stability error with categorization."""

    def __init__(
        self,
        message: str,
        category: ErrorCategory,
        severity: Severity,
        recoverable: bool = True,
    ):
        self.message = message
        self.category = category
        self.severity = severity
        self.recoverable = recoverable
        super().__init__(message)


class StabilityWrapper:
    """Wraps functions with stability guarantees."""

    @staticmethod
    def wrap(
        func: Callable,
        error_category: ErrorCategory = ErrorCategory.NETWORK,
        severity: Severity = Severity.MEDIUM,
        fallback: Optional[Any] = None,
    ) -> Callable:
        """Wrap a function with stability handling."""

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                raise StabilityError(
                    str(e),
                    error_category,
                    severity,
                    recoverable=fallback is not None,
                ) from e

        return wrapper
