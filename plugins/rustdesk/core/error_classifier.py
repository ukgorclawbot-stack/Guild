from enum import Enum
from typing import Optional


class ErrorCategory(Enum):
    NETWORK = "NETWORK"
    TIMEOUT = "TIMEOUT"
    MISSING_DEPENDENCY = "MISSING_DEPENDENCY"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    UNEXPECTED_ANSWER = "UNEXPECTED_ANSWER"
    AUTHENTICATION = "AUTHENTICATION"
    RATE_LIMIT = "RATE_LIMIT"
    UNKNOWN = "UNKNOWN"


class ErrorSeverity(Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ClassifiedError:
    def __init__(
        self,
        category: ErrorCategory,
        severity: ErrorSeverity,
        message: str,
        original_error: Optional[Exception] = None,
    ):
        self.category = category
        self.severity = severity
        self.message = message
        self.original_error = original_error


class RustdeskErrorClassifier:
    def __init__(self):
        self.error_patterns = {
            "config_missing": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.CRITICAL,
            ),
            "endpoint_missing": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.CRITICAL,
            ),
            "http_error": (ErrorCategory.NETWORK, ErrorSeverity.HIGH),
            "json_decode_error": (
                ErrorCategory.UNEXPECTED_ANSWER,
                ErrorSeverity.MEDIUM,
            ),
            "token_error": (
                ErrorCategory.AUTHENTICATION,
                ErrorSeverity.CRITICAL,
            ),
            "request_timeout": (ErrorCategory.TIMEOUT, ErrorSeverity.HIGH),
        }

    def classify(self, error: Exception) -> ClassifiedError:
        error_str = str(error).lower()

        if "config" in error_str and "missing" in error_str:
            category, severity = self.error_patterns["config_missing"]
        elif "endpoint" in error_str and "missing" in error_str:
            category, severity = self.error_patterns["endpoint_missing"]
        elif "http" in error_str or "status" in error_str:
            category, severity = self.error_patterns["http_error"]
        elif "json" in error_str and "decode" in error_str:
            category, severity = self.error_patterns["json_decode_error"]
        elif "token" in error_str or "authorization" in error_str:
            category, severity = self.error_patterns["token_error"]
        elif "timeout" in error_str:
            category, severity = self.error_patterns["request_timeout"]
        else:
            category = ErrorCategory.UNKNOWN
            severity = ErrorSeverity.MEDIUM

        return ClassifiedError(
            category=category,
            severity=severity,
            message=str(error),
            original_error=error,
        )
