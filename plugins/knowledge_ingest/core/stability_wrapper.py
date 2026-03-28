"""Stability wrapper for knowledge_ingest plugin."""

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
    """Wraps functions with stability guarantees for knowledge_ingest."""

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
            except StabilityError:
                raise
            except Exception as e:
                if fallback is not None:
                    return fallback
                raise StabilityError(
                    str(e),
                    error_category,
                    severity,
                    recoverable=fallback is not None,
                ) from e

        return wrapper

    @staticmethod
    def safe_ingest(func: Callable) -> Callable:
        """Decorator for safe document ingestion."""
        return StabilityWrapper.wrap(
            func,
            error_category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=Severity.MEDIUM,
            fallback={"status": "fallback", "ingested": False},
        )
