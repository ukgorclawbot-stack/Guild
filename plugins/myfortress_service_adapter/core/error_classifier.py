"""Error classifier for myfortress_service_adapter plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """MyFortress Service Adapter error types."""

    NO_ENDPOINT = "no_endpoint"
    HTTP_TIMEOUT = "http_timeout"
    INVALID_JSON = "invalid_json"
    HTTP_ERROR = "http_error"
    MISSING_ENDPOINTS = "missing_endpoints"
    MANIFEST_ERROR = "manifest_error"


class ErrorClassifier:
    """Classifies errors for myfortress_service_adapter."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "endpoint" in error_str:
            return ErrorType.NO_ENDPOINT
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.HTTP_TIMEOUT
        elif "json" in error_str or "invalid" in error_str:
            return ErrorType.INVALID_JSON
        elif "http" in error_str or "status" in error_str:
            return ErrorType.HTTP_ERROR
        elif "missing" in error_str:
            return ErrorType.MISSING_ENDPOINTS
        elif "manifest" in error_str:
            return ErrorType.MANIFEST_ERROR

        return ErrorType.HTTP_ERROR
