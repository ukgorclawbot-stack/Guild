"""
Go2rtc Error Classifier - Domain-Specific Error Detection

Classifies errors from go2rtc streaming operations into structured categories:
- Configuration failures (base_url not configured, endpoint not configured)
- HTTP errors and connection failures
- URL parsing errors (URLError, DNS failures)
- Timeout errors from slow responses
- Authentication failures with missing environment variables
- JSON parsing errors from corrupted streams
"""

from __future__ import annotations

from typing import Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
)


class Go2rtcErrorClassifier(ErrorClassifier):
    """
    Domain-specific error classifier for go2rtc streaming operations.

    Handles errors from:
    - Stream configuration and initialization
    - HTTP connectivity to go2rtc service
    - Stream endpoint management
    - URL parsing and resolution
    - Authentication and credential handling
    - Stream data parsing
    """

    def classify(self, error: Exception) -> ErrorClassification:
        """
        Classify a go2rtc error into category and severity.
        """
        error_str = str(error).lower()
        error_type = type(error).__name__

        # Configuration not set - graceful disable
        if self._is_config_missing_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Configure base_url or endpoint in go2rtc settings",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Service unreachable (HTTP errors)
        if self._is_http_error(error):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Check go2rtc service status and availability",
                policy_gate_required=False,
                fallback_available=True,
            )

        # URL/DNS errors
        if self._is_url_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Check DNS resolution and stream endpoint URL",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Connection timeouts
        if self._is_timeout_error(error):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Increase timeout or check go2rtc service responsiveness",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Authentication failures
        if self._is_auth_failure_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify authentication credentials and environment variables",
                policy_gate_required=True,
                fallback_available=False,
            )

        # JSON parsing errors
        if self._is_json_parse_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Check stream data format and go2rtc output structure",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Missing required path parameters
        if self._is_missing_parameter_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Provide all required path parameters for stream configuration",
                policy_gate_required=False,
                fallback_available=False,
            )

        # Default: unexpected answer
        return ErrorClassification(
            category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Go2rtc error: {error_type}",
            policy_gate_required=False,
            fallback_available=True,
        )

    # Error detection methods
    def _is_config_missing_error(self, error: Exception) -> bool:
        """Check if error is from missing configuration."""
        error_str = str(error).lower()
        keywords = [
            "base_url not configured",
            "endpoint not configured",
            "not configured",
            "configuration required",
            "missing configuration",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_http_error(self, error: Exception) -> bool:
        """Check if error is an HTTP error."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "httperror",
            "http error",
            "400",
            "401",
            "403",
            "404",
            "500",
            "502",
            "503",
            "504",
            "service unavailable",
        ]
        return (
            error_type == "HTTPError"
            or "http" in error_type.lower()
            or any(kw in error_str for kw in keywords)
        )

    def _is_url_error(self, error: Exception) -> bool:
        """Check if error is a URL or DNS error."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "urlerror",
            "url error",
            "dns",
            "name resolution",
            "getaddrinfo failed",
            "invalid url",
            "malformed url",
        ]
        return (
            error_type == "URLError"
            or "urlerror" in error_type.lower()
            or any(kw in error_str for kw in keywords)
        )

    def _is_timeout_error(self, error: Exception) -> bool:
        """Check if error is a timeout."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "timeout",
            "timed out",
            "connection timeout",
        ]
        return error_type == "TimeoutError" or any(kw in error_str for kw in keywords)

    def _is_auth_failure_error(self, error: Exception) -> bool:
        """Check if error is authentication failure."""
        error_str = str(error).lower()
        keywords = [
            "auth",
            "authentication",
            "unauthorized",
            "401",
            "forbidden",
            "permission denied",
            "invalid credentials",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_json_parse_error(self, error: Exception) -> bool:
        """Check if error is from JSON parsing."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "json decode",
            "json.decoder",
            "decode error",
            "invalid json",
            "json parse",
        ]
        return error_type in ["JSONDecodeError", "ValueError"] or any(
            kw in error_str for kw in keywords
        )

    def _is_missing_parameter_error(self, error: Exception) -> bool:
        """Check if error is from missing parameters."""
        error_str = str(error).lower()
        keywords = [
            "missing path_params",
            "missing parameter",
            "required parameter",
            "missing required",
            "path_params",
        ]
        return any(kw in error_str for kw in keywords)
