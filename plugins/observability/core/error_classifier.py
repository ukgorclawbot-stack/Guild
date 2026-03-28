"""Error classifier for observability plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Error types for observability."""

    METRICS_COLLECTION_ERROR = "metrics_collection_error"
    TRACE_EXPORT_ERROR = "trace_export_error"
    LOG_AGGREGATION_ERROR = "log_aggregation_error"
    STORAGE_FULL = "storage_full"
    SAMPLING_ERROR = "sampling_error"
    CONNECTION_ERROR = "connection_error"
    TIMEOUT = "timeout"


class ErrorClassifier:
    """Classifies errors for observability."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error based on its message and type."""
        error_str = str(error).lower()
        error_type = type(error).__name__.lower()

        if "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT

        if "connection" in error_str or "connect" in error_str:
            return ErrorType.CONNECTION_ERROR

        if "metric" in error_str or "collect" in error_str:
            return ErrorType.METRICS_COLLECTION_ERROR

        if "trace" in error_str or "span" in error_str or "export" in error_str:
            return ErrorType.TRACE_EXPORT_ERROR

        if "log" in error_str or "aggregat" in error_str:
            return ErrorType.LOG_AGGREGATION_ERROR

        if "storage" in error_str or "full" in error_str or "disk" in error_str:
            return ErrorType.STORAGE_FULL

        if "sample" in error_str or "sampling" in error_str:
            return ErrorType.SAMPLING_ERROR

        return ErrorType.METRICS_COLLECTION_ERROR

    @staticmethod
    def is_retryable(error_type: ErrorType) -> bool:
        """Check if an error type is retryable."""
        retryable = {
            ErrorType.CONNECTION_ERROR,
            ErrorType.TIMEOUT,
            ErrorType.TRACE_EXPORT_ERROR,
        }
        return error_type in retryable
