"""Error classifier for plugin_capability_mapper plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Plugin Capability Mapper error types."""

    MAPPING_FAILURE = "mapping_failure"
    CAPABILITY_MISMATCH = "capability_mismatch"
    SOURCE_NOT_FOUND = "source_not_found"
    TARGET_NOT_FOUND = "target_not_found"
    TIMEOUT = "timeout"
    INCOMPATIBLE_VERSIONS = "incompatible_versions"
    CIRCULAR_DEPENDENCY = "circular_dependency"


class ErrorClassifier:
    """Classifies errors for plugin_capability_mapper."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "mapping" in error_str or "map" in error_str:
            return ErrorType.MAPPING_FAILURE
        elif "mismatch" in error_str or "incompatible" in error_str:
            return ErrorType.CAPABILITY_MISMATCH
        elif "source" in error_str and "not found" in error_str:
            return ErrorType.SOURCE_NOT_FOUND
        elif "target" in error_str and "not found" in error_str:
            return ErrorType.TARGET_NOT_FOUND
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT
        elif "version" in error_str:
            return ErrorType.INCOMPATIBLE_VERSIONS
        elif "circular" in error_str or "cycle" in error_str:
            return ErrorType.CIRCULAR_DEPENDENCY

        return ErrorType.MAPPING_FAILURE
