"""Error classifier for llm_router plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """LLM Router error types."""

    PROVIDER_EXHAUSTION = "provider_exhaustion"
    EXCEPTION_HANDLING = "exception_handling"
    MISSING_VALIDATION = "missing_validation"
    TIMEOUT = "timeout"
    JSON_PARSE = "json_parse"
    UNKNOWN_CAPABILITIES = "unknown_capabilities"


class ErrorClassifier:
    """Classifies errors for llm_router."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "no provider" in error_str or "exhausted" in error_str:
            return ErrorType.PROVIDER_EXHAUSTION
        elif "validation" in error_str:
            return ErrorType.MISSING_VALIDATION
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT
        elif "json" in error_str or "decode" in error_str:
            return ErrorType.JSON_PARSE
        elif "capability" in error_str or "capability" in error_str:
            return ErrorType.UNKNOWN_CAPABILITIES

        return ErrorType.EXCEPTION_HANDLING
