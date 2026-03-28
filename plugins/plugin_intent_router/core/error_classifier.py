"""Error classifier for plugin_intent_router plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Plugin Intent Router error types."""

    ROUTING_FAILURE = "routing_failure"
    INTENT_UNRECOGNIZED = "intent_unrecognized"
    NO_MATCHING_PLUGIN = "no_matching_plugin"
    AMBIGUOUS_INTENT = "ambiguous_intent"
    TIMEOUT = "timeout"
    PLUGIN_UNAVAILABLE = "plugin_unavailable"
    CLASSIFICATION_ERROR = "classification_error"


class ErrorClassifier:
    """Classifies errors for plugin_intent_router."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "routing" in error_str or "route" in error_str:
            return ErrorType.ROUTING_FAILURE
        elif "unrecognized" in error_str or "unknown intent" in error_str:
            return ErrorType.INTENT_UNRECOGNIZED
        elif "no match" in error_str or "no plugin" in error_str:
            return ErrorType.NO_MATCHING_PLUGIN
        elif "ambiguous" in error_str or "multiple" in error_str:
            return ErrorType.AMBIGUOUS_INTENT
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT
        elif "unavailable" in error_str or "offline" in error_str:
            return ErrorType.PLUGIN_UNAVAILABLE
        elif "classify" in error_str or "classification" in error_str:
            return ErrorType.CLASSIFICATION_ERROR

        return ErrorType.ROUTING_FAILURE
