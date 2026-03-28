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


class SkyvernErrorClassifier:
    def __init__(self):
        self.error_patterns = {
            "service_connection_timeout": (
                ErrorCategory.NETWORK,
                ErrorSeverity.HIGH,
            ),
            "file_not_found": (
                ErrorCategory.MISSING_DEPENDENCY,
                ErrorSeverity.MEDIUM,
            ),
            "api_error": (ErrorCategory.NETWORK, ErrorSeverity.HIGH),
            "workflow_lookup_failure": (
                ErrorCategory.UNEXPECTED_ANSWER,
                ErrorSeverity.MEDIUM,
            ),
            "json_parse_error": (
                ErrorCategory.UNEXPECTED_ANSWER,
                ErrorSeverity.MEDIUM,
            ),
            "session_closed": (ErrorCategory.NETWORK, ErrorSeverity.HIGH),
        }

    def classify(self, error: Exception) -> ClassifiedError:
        error_str = str(error).lower()

        if "timeout" in error_str and "connection" in error_str:
            category, severity = self.error_patterns["service_connection_timeout"]
        elif "file" in error_str and "not found" in error_str:
            category, severity = self.error_patterns["file_not_found"]
        elif "api" in error_str or "request" in error_str:
            category, severity = self.error_patterns["api_error"]
        elif "workflow" in error_str and (
            "not found" in error_str or "lookup" in error_str
        ):
            category, severity = self.error_patterns["workflow_lookup_failure"]
        elif "json" in error_str and "parse" in error_str:
            category, severity = self.error_patterns["json_parse_error"]
        elif "session" in error_str and "closed" in error_str:
            category, severity = self.error_patterns["session_closed"]
        else:
            category = ErrorCategory.UNKNOWN
            severity = ErrorSeverity.MEDIUM

        return ClassifiedError(
            category=category,
            severity=severity,
            message=str(error),
            original_error=error,
        )
