"""Error classifier for merlin_service_adapter plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Merlin Service Adapter error types."""

    NO_ENDPOINT = "no_endpoint"
    HTTP_TIMEOUT = "http_timeout"
    NON_JSON_RESPONSE = "non_json_response"
    HTTP_ERROR = "http_error"
    MANIFEST_FAILURE = "manifest_failure"
    CONNECTION_REFUSED = "connection_refused"


class ErrorClassifier:
    """Classifies errors for merlin_service_adapter."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "endpoint" in error_str:
            return ErrorType.NO_ENDPOINT
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.HTTP_TIMEOUT
        elif "json" in error_str or "parse" in error_str:
            return ErrorType.NON_JSON_RESPONSE
        elif "http" in error_str or "status" in error_str:
            return ErrorType.HTTP_ERROR
        elif "manifest" in error_str:
            return ErrorType.MANIFEST_FAILURE
        elif "refused" in error_str or "connection" in error_str:
            return ErrorType.CONNECTION_REFUSED

        return ErrorType.HTTP_ERROR
