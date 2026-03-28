"""Error classifier for knowledge_ingest plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Error types for knowledge_ingest."""

    PARSE_ERROR = "parse_error"
    ENCODING_ERROR = "encoding_error"
    FORMAT_UNSUPPORTED = "format_unsupported"
    CONTENT_TOO_LARGE = "content_too_large"
    EXTRACTION_FAILED = "extraction_failed"
    TIMEOUT = "timeout"
    STORAGE_ERROR = "storage_error"


class ErrorClassifier:
    """Classifies errors for knowledge_ingest."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error based on its message and type."""
        error_str = str(error).lower()
        error_type = type(error).__name__.lower()

        if "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT

        if "parse" in error_str or "parsing" in error_str:
            return ErrorType.PARSE_ERROR

        if "encoding" in error_str or "decode" in error_str or "codec" in error_str:
            return ErrorType.ENCODING_ERROR

        if "unsupported" in error_str or "format" in error_str:
            return ErrorType.FORMAT_UNSUPPORTED

        if "too large" in error_str or "size" in error_str or "memory" in error_str:
            return ErrorType.CONTENT_TOO_LARGE

        if "extract" in error_str or "content" in error_str:
            return ErrorType.EXTRACTION_FAILED

        if "storage" in error_str or "write" in error_str or "save" in error_str:
            return ErrorType.STORAGE_ERROR

        return ErrorType.EXTRACTION_FAILED

    @staticmethod
    def is_retryable(error_type: ErrorType) -> bool:
        """Check if an error type is retryable."""
        retryable = {
            ErrorType.TIMEOUT,
            ErrorType.STORAGE_ERROR,
        }
        return error_type in retryable
