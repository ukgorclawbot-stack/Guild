"""Error classifier for resource_broker plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Error types for resource_broker."""

    RESOURCE_UNAVAILABLE = "resource_unavailable"
    ALLOCATION_FAILED = "allocation_failed"
    QUOTA_EXCEEDED = "quota_exceeded"
    LOCK_CONTENTION = "lock_contention"
    LEASE_EXPIRED = "lease_expired"
    INVALID_RESOURCE = "invalid_resource"
    TIMEOUT = "timeout"


class ErrorClassifier:
    """Classifies errors for resource_broker."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error based on its message and type."""
        error_str = str(error).lower()
        error_type = type(error).__name__.lower()

        if "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT

        if "unavailable" in error_str or "not found" in error_str:
            return ErrorType.RESOURCE_UNAVAILABLE

        if "allocat" in error_str or "assign" in error_str:
            return ErrorType.ALLOCATION_FAILED

        if "quota" in error_str or "limit" in error_str or "exceed" in error_str:
            return ErrorType.QUOTA_EXCEEDED

        if "lock" in error_str or "contention" in error_str or "busy" in error_str:
            return ErrorType.LOCK_CONTENTION

        if "lease" in error_str or "expire" in error_str or "ttl" in error_str:
            return ErrorType.LEASE_EXPIRED

        if "invalid" in error_str or "resource" in error_str:
            return ErrorType.INVALID_RESOURCE

        return ErrorType.ALLOCATION_FAILED

    @staticmethod
    def is_retryable(error_type: ErrorType) -> bool:
        """Check if an error type is retryable."""
        retryable = {
            ErrorType.RESOURCE_UNAVAILABLE,
            ErrorType.LOCK_CONTENTION,
            ErrorType.TIMEOUT,
            ErrorType.LEASE_EXPIRED,
        }
        return error_type in retryable
