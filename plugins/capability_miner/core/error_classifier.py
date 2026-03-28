"""Error classifier for capability_miner plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Capability Miner error types."""

    EXTRACTION_FAILURE = "extraction_failure"
    PARSING_ERROR = "parsing_error"
    PLUGIN_NOT_FOUND = "plugin_not_found"
    CAPABILITY_SCHEMA_INVALID = "capability_schema_invalid"
    TIMEOUT = "timeout"
    MINING_DEPTH_EXCEEDED = "mining_depth_exceeded"
    PERMISSION_DENIED = "permission_denied"


class ErrorClassifier:
    """Classifies errors for capability_miner."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "extract" in error_str or "mining" in error_str:
            return ErrorType.EXTRACTION_FAILURE
        elif "parse" in error_str or "invalid format" in error_str:
            return ErrorType.PARSING_ERROR
        elif "not found" in error_str or "missing plugin" in error_str:
            return ErrorType.PLUGIN_NOT_FOUND
        elif "schema" in error_str or "validation" in error_str:
            return ErrorType.CAPABILITY_SCHEMA_INVALID
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT
        elif "depth" in error_str or "recursion" in error_str:
            return ErrorType.MINING_DEPTH_EXCEEDED
        elif "permission" in error_str or "access denied" in error_str:
            return ErrorType.PERMISSION_DENIED

        return ErrorType.EXTRACTION_FAILURE
