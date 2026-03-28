"""Error classifier for notification_hub plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Error types for notification_hub."""

    DELIVERY_FAILED = "delivery_failed"
    CHANNEL_UNAVAILABLE = "channel_unavailable"
    RATE_LIMITED = "rate_limited"
    INVALID_RECIPIENT = "invalid_recipient"
    TEMPLATE_ERROR = "template_error"
    AUTHENTICATION_ERROR = "authentication_error"
    TIMEOUT = "timeout"


class ErrorClassifier:
    """Classifies errors for notification_hub."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error based on its message and type."""
        error_str = str(error).lower()
        error_type = type(error).__name__.lower()

        if "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT

        if "auth" in error_str or "credential" in error_str or "token" in error_str:
            return ErrorType.AUTHENTICATION_ERROR

        if "delivery" in error_str or "send" in error_str or "failed" in error_str:
            return ErrorType.DELIVERY_FAILED

        if (
            "channel" in error_str
            or "unavailable" in error_str
            or "offline" in error_str
        ):
            return ErrorType.CHANNEL_UNAVAILABLE

        if "rate" in error_str or "limit" in error_str or "throttle" in error_str:
            return ErrorType.RATE_LIMITED

        if "recipient" in error_str or "address" in error_str or "invalid" in error_str:
            return ErrorType.INVALID_RECIPIENT

        if "template" in error_str or "render" in error_str or "format" in error_str:
            return ErrorType.TEMPLATE_ERROR

        return ErrorType.DELIVERY_FAILED

    @staticmethod
    def is_retryable(error_type: ErrorType) -> bool:
        """Check if an error type is retryable."""
        retryable = {
            ErrorType.DELIVERY_FAILED,
            ErrorType.CHANNEL_UNAVAILABLE,
            ErrorType.RATE_LIMITED,
            ErrorType.TIMEOUT,
        }
        return error_type in retryable
