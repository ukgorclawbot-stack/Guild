"""Error classifier for discovery_engine plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Discovery Engine error types."""

    DISCOVERY_FAILURE = "discovery_failure"
    SERVICE_UNREACHABLE = "service_unreachable"
    SCAN_TIMEOUT = "scan_timeout"
    INVALID_ENDPOINT = "invalid_endpoint"
    TIMEOUT = "timeout"
    AUTHENTICATION_REQUIRED = "authentication_required"
    PROTOCOL_MISMATCH = "protocol_mismatch"


class ErrorClassifier:
    """Classifies errors for discovery_engine."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "discover" in error_str or "scan" in error_str:
            return ErrorType.DISCOVERY_FAILURE
        elif "unreachable" in error_str or "connection refused" in error_str:
            return ErrorType.SERVICE_UNREACHABLE
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT
        elif "endpoint" in error_str or "url" in error_str:
            return ErrorType.INVALID_ENDPOINT
        elif "auth" in error_str or "unauthorized" in error_str:
            return ErrorType.AUTHENTICATION_REQUIRED
        elif "protocol" in error_str or "version" in error_str:
            return ErrorType.PROTOCOL_MISMATCH

        return ErrorType.DISCOVERY_FAILURE
