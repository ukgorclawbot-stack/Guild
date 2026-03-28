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


class PlaywrightErrorClassifier:
    def __init__(self):
        self.error_patterns = {
            "import_error": (
                ErrorCategory.MISSING_DEPENDENCY,
                ErrorSeverity.CRITICAL,
            ),
            "browser_launch_failure": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.CRITICAL,
            ),
            "navigation_timeout": (ErrorCategory.TIMEOUT, ErrorSeverity.HIGH),
            "selector_error": (
                ErrorCategory.UNEXPECTED_ANSWER,
                ErrorSeverity.MEDIUM,
            ),
            "viewport_error": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.MEDIUM,
            ),
            "context_creation_failure": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.HIGH,
            ),
        }

    def classify(self, error: Exception) -> ClassifiedError:
        error_str = str(error).lower()

        if "playwright" in error_str or "import" in error_str:
            category, severity = self.error_patterns["import_error"]
        elif "browser" in error_str and "launch" in error_str:
            category, severity = self.error_patterns["browser_launch_failure"]
        elif "timeout" in error_str and "navigation" in error_str:
            category, severity = self.error_patterns["navigation_timeout"]
        elif "selector" in error_str or "locator" in error_str:
            category, severity = self.error_patterns["selector_error"]
        elif "viewport" in error_str:
            category, severity = self.error_patterns["viewport_error"]
        elif "context" in error_str:
            category, severity = self.error_patterns["context_creation_failure"]
        else:
            category = ErrorCategory.UNKNOWN
            severity = ErrorSeverity.MEDIUM

        return ClassifiedError(
            category=category,
            severity=severity,
            message=str(error),
            original_error=error,
        )
