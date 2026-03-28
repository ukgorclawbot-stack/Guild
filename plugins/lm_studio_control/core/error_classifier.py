"""Error classifier for lm_studio_control plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """LM Studio Control error types."""

    HTTP_REQUEST_FAILURE = "http_request_failure"
    STREAMING_NOT_SUPPORTED = "streaming_not_supported"
    MISSING_VALIDATION = "missing_validation"
    LOCAL_AGENT_UNAVAILABLE = "local_agent_unavailable"
    AUTH_FAILURE = "auth_failure"


class ErrorClassifier:
    """Classifies errors for lm_studio_control."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "http" in error_str or "request" in error_str:
            return ErrorType.HTTP_REQUEST_FAILURE
        elif "stream" in error_str:
            return ErrorType.STREAMING_NOT_SUPPORTED
        elif "validation" in error_str:
            return ErrorType.MISSING_VALIDATION
        elif "agent" in error_str or "unavailable" in error_str:
            return ErrorType.LOCAL_AGENT_UNAVAILABLE
        elif "auth" in error_str or "unauthorized" in error_str:
            return ErrorType.AUTH_FAILURE

        return ErrorType.HTTP_REQUEST_FAILURE
