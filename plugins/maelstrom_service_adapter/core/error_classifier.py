"""Error classifier for maelstrom_service_adapter plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Maelstrom Service Adapter error types."""

    NO_ENDPOINT = "no_endpoint"
    INVALID_FORMAT = "invalid_format"
    INVALID_PORT = "invalid_port"
    SOCKET_TIMEOUT = "socket_timeout"
    CONNECTION_ERROR = "connection_error"
    MANIFEST_LOAD = "manifest_load"


class ErrorClassifier:
    """Classifies errors for maelstrom_service_adapter."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "endpoint" in error_str:
            return ErrorType.NO_ENDPOINT
        elif "format" in error_str or "invalid" in error_str:
            return ErrorType.INVALID_FORMAT
        elif "port" in error_str:
            return ErrorType.INVALID_PORT
        elif "socket" in error_str or "timeout" in error_str:
            return ErrorType.SOCKET_TIMEOUT
        elif "connection" in error_str or "refused" in error_str:
            return ErrorType.CONNECTION_ERROR
        elif "manifest" in error_str:
            return ErrorType.MANIFEST_LOAD

        return ErrorType.CONNECTION_ERROR
