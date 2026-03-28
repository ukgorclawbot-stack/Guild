"""Error classifier for vector_store plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Error types for vector_store."""

    CONNECTION_ERROR = "connection_error"
    INDEX_NOT_FOUND = "index_not_found"
    DIMENSION_MISMATCH = "dimension_mismatch"
    QUERY_ERROR = "query_error"
    EMBEDDING_ERROR = "embedding_error"
    CAPACITY_EXCEEDED = "capacity_exceeded"
    TIMEOUT = "timeout"


class ErrorClassifier:
    """Classifies errors for vector_store."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error based on its message and type."""
        error_str = str(error).lower()
        error_type = type(error).__name__.lower()

        if "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT

        if "connection" in error_str or "connect" in error_str:
            return ErrorType.CONNECTION_ERROR

        if "index" in error_str and (
            "not found" in error_str or "missing" in error_str
        ):
            return ErrorType.INDEX_NOT_FOUND

        if "dimension" in error_str or "shape" in error_str or "mismatch" in error_str:
            return ErrorType.DIMENSION_MISMATCH

        if "query" in error_str or "search" in error_str:
            return ErrorType.QUERY_ERROR

        if "embedding" in error_str or "vector" in error_str:
            return ErrorType.EMBEDDING_ERROR

        if "capacity" in error_str or "full" in error_str or "limit" in error_str:
            return ErrorType.CAPACITY_EXCEEDED

        return ErrorType.QUERY_ERROR

    @staticmethod
    def is_retryable(error_type: ErrorType) -> bool:
        """Check if an error type is retryable."""
        retryable = {
            ErrorType.CONNECTION_ERROR,
            ErrorType.TIMEOUT,
            ErrorType.QUERY_ERROR,
        }
        return error_type in retryable
