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


class AirflowErrorClassifier:
    def __init__(self):
        self.error_patterns = {
            "health_check_failed": (
                ErrorCategory.NETWORK,
                ErrorSeverity.HIGH,
            ),
            "dag_creation_failed": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.HIGH,
            ),
            "dag_not_found": (
                ErrorCategory.UNEXPECTED_ANSWER,
                ErrorSeverity.MEDIUM,
            ),
            "auth_header_error": (
                ErrorCategory.AUTHENTICATION,
                ErrorSeverity.CRITICAL,
            ),
            "dag_run_trigger_failed": (
                ErrorCategory.NETWORK,
                ErrorSeverity.HIGH,
            ),
            "session_timeout": (ErrorCategory.TIMEOUT, ErrorSeverity.HIGH),
        }

    def classify(self, error: Exception) -> ClassifiedError:
        error_str = str(error).lower()

        if "health" in error_str and "check" in error_str:
            category, severity = self.error_patterns["health_check_failed"]
        elif "dag" in error_str and "creation" in error_str:
            category, severity = self.error_patterns["dag_creation_failed"]
        elif "dag" in error_str and "not found" in error_str:
            category, severity = self.error_patterns["dag_not_found"]
        elif "auth" in error_str or "header" in error_str:
            category, severity = self.error_patterns["auth_header_error"]
        elif "dag" in error_str and "trigger" in error_str:
            category, severity = self.error_patterns["dag_run_trigger_failed"]
        elif "session" in error_str and "timeout" in error_str:
            category, severity = self.error_patterns["session_timeout"]
        else:
            category = ErrorCategory.UNKNOWN
            severity = ErrorSeverity.MEDIUM

        return ClassifiedError(
            category=category,
            severity=severity,
            message=str(error),
            original_error=error,
        )
