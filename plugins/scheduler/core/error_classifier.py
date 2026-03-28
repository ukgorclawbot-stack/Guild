"""Error classifier for scheduler plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Error types for scheduler."""

    SCHEDULE_CONFLICT = "schedule_conflict"
    EXECUTION_FAILED = "execution_failed"
    MISSED_DEADLINE = "missed_deadline"
    DEPENDENCY_UNMET = "dependency_unmet"
    CRON_PARSE_ERROR = "cron_parse_error"
    TASK_NOT_FOUND = "task_not_found"
    TIMEOUT = "timeout"


class ErrorClassifier:
    """Classifies errors for scheduler."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error based on its message and type."""
        error_str = str(error).lower()
        error_type = type(error).__name__.lower()

        if "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT

        if "conflict" in error_str or "overlap" in error_str:
            return ErrorType.SCHEDULE_CONFLICT

        if "execution" in error_str or "run" in error_str or "failed" in error_str:
            return ErrorType.EXECUTION_FAILED

        if "deadline" in error_str or "missed" in error_str or "late" in error_str:
            return ErrorType.MISSED_DEADLINE

        if "dependency" in error_str or "depends" in error_str or "unmet" in error_str:
            return ErrorType.DEPENDENCY_UNMET

        if "cron" in error_str or "parse" in error_str or "expression" in error_str:
            return ErrorType.CRON_PARSE_ERROR

        if "not found" in error_str or "task" in error_str or "missing" in error_str:
            return ErrorType.TASK_NOT_FOUND

        return ErrorType.EXECUTION_FAILED

    @staticmethod
    def is_retryable(error_type: ErrorType) -> bool:
        """Check if an error type is retryable."""
        retryable = {
            ErrorType.EXECUTION_FAILED,
            ErrorType.DEPENDENCY_UNMET,
            ErrorType.TIMEOUT,
        }
        return error_type in retryable
