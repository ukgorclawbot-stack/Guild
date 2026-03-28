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


class FlowLauncherErrorClassifier:
    def __init__(self):
        self.error_patterns = {
            "missing_parameters": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.HIGH,
            ),
            "subprocess_execution_failure": (
                ErrorCategory.UNEXPECTED_ANSWER,
                ErrorSeverity.HIGH,
            ),
            "permission_denied": (
                ErrorCategory.AUTHENTICATION,
                ErrorSeverity.HIGH,
            ),
            "invalid_config": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.MEDIUM,
            ),
            "file_not_found": (
                ErrorCategory.MISSING_DEPENDENCY,
                ErrorSeverity.MEDIUM,
            ),
            "index_not_readable": (
                ErrorCategory.MISSING_DEPENDENCY,
                ErrorSeverity.MEDIUM,
            ),
        }

    def classify(self, error: Exception) -> ClassifiedError:
        error_str = str(error).lower()

        if "parameter" in error_str and "missing" in error_str:
            category, severity = self.error_patterns["missing_parameters"]
        elif "subprocess" in error_str or "execution" in error_str:
            category, severity = self.error_patterns["subprocess_execution_failure"]
        elif "permission" in error_str and "denied" in error_str:
            category, severity = self.error_patterns["permission_denied"]
        elif "config" in error_str and "invalid" in error_str:
            category, severity = self.error_patterns["invalid_config"]
        elif "file" in error_str and "not found" in error_str:
            category, severity = self.error_patterns["file_not_found"]
        elif "index" in error_str and "readable" in error_str:
            category, severity = self.error_patterns["index_not_readable"]
        else:
            category = ErrorCategory.UNKNOWN
            severity = ErrorSeverity.MEDIUM

        return ClassifiedError(
            category=category,
            severity=severity,
            message=str(error),
            original_error=error,
        )
