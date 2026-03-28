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


class N8nErrorClassifier:
    def __init__(self):
        self.error_patterns = {
            "config_missing": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.CRITICAL,
            ),
            "missing_parameters": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.HIGH,
            ),
            "http_error": (ErrorCategory.NETWORK, ErrorSeverity.HIGH),
            "json_decode_error": (
                ErrorCategory.UNEXPECTED_ANSWER,
                ErrorSeverity.MEDIUM,
            ),
            "endpoint_not_found": (
                ErrorCategory.CONFIGURATION_ERROR,
                ErrorSeverity.MEDIUM,
            ),
            "api_token_error": (
                ErrorCategory.AUTHENTICATION,
                ErrorSeverity.CRITICAL,
            ),
        }

    def classify(self, error: Exception) -> ClassifiedError:
        error_str = str(error).lower()

        if "config" in error_str and "missing" in error_str:
            category, severity = self.error_patterns["config_missing"]
        elif "parameter" in error_str and "missing" in error_str:
            category, severity = self.error_patterns["missing_parameters"]
        elif "http" in error_str or "status" in error_str:
            category, severity = self.error_patterns["http_error"]
        elif "json" in error_str and "decode" in error_str:
            category, severity = self.error_patterns["json_decode_error"]
        elif "endpoint" in error_str and "not found" in error_str:
            category, severity = self.error_patterns["endpoint_not_found"]
        elif "api" in error_str and ("token" in error_str or "key" in error_str):
            category, severity = self.error_patterns["api_token_error"]
        else:
            category = ErrorCategory.UNKNOWN
            severity = ErrorSeverity.MEDIUM

        return ClassifiedError(
            category=category,
            severity=severity,
            message=str(error),
            original_error=error,
        )
