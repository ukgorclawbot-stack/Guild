"""Error classifier for maelstrom plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Maelstrom error types."""

    IMPORT_ERROR = "import_error"
    TIMEOUT = "timeout"
    GRPC_NOT_IMPLEMENTED = "grpc_not_implemented"
    JSON_DECODE = "json_decode"
    CONFIG_FAILURE = "config_failure"
    STREAM_DROP = "stream_drop"


class ErrorClassifier:
    """Classifies errors for maelstrom."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "import" in error_str or "modulenotfound" in error_str:
            return ErrorType.IMPORT_ERROR
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT
        elif "grpc" in error_str or "not implemented" in error_str:
            return ErrorType.GRPC_NOT_IMPLEMENTED
        elif "json" in error_str or "decode" in error_str:
            return ErrorType.JSON_DECODE
        elif "config" in error_str:
            return ErrorType.CONFIG_FAILURE
        elif "stream" in error_str or "drop" in error_str:
            return ErrorType.STREAM_DROP

        return ErrorType.CONFIG_FAILURE
