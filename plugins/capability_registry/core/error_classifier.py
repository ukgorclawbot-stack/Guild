"""Error classifier for capability_registry plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Capability Registry error types."""

    REGISTRATION_FAILURE = "registration_failure"
    DUPLICATE_CAPABILITY = "duplicate_capability"
    CAPABILITY_NOT_FOUND = "capability_not_found"
    INVALID_CAPABILITY_FORMAT = "invalid_capability_format"
    TIMEOUT = "timeout"
    STORAGE_ERROR = "storage_error"
    CONFLICT_ERROR = "conflict_error"


class ErrorClassifier:
    """Classifies errors for capability_registry."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "register" in error_str or "registration" in error_str:
            return ErrorType.REGISTRATION_FAILURE
        elif "duplicate" in error_str or "already exists" in error_str:
            return ErrorType.DUPLICATE_CAPABILITY
        elif "not found" in error_str or "missing" in error_str:
            return ErrorType.CAPABILITY_NOT_FOUND
        elif "invalid" in error_str or "format" in error_str:
            return ErrorType.INVALID_CAPABILITY_FORMAT
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT
        elif "storage" in error_str or "persist" in error_str:
            return ErrorType.STORAGE_ERROR
        elif "conflict" in error_str or "concurrent" in error_str:
            return ErrorType.CONFLICT_ERROR

        return ErrorType.REGISTRATION_FAILURE
