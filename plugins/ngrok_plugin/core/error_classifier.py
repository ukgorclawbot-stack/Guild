"""
Ngrok Plugin Error Classifier - Domain-Specific Error Detection

Classifies errors from ngrok tunneling operations into structured categories:
- Ngrok CLI not installed or not found
- API unavailability and connection errors
- Authentication failures with invalid tokens
- Timeout errors during tunnel operations and shutdown
- Tunnel URL resolution failures
- Already running tunnel detection
"""

from __future__ import annotations

from typing import Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
)


class NgrokPluginErrorClassifier(ErrorClassifier):
    """
    Domain-specific error classifier for ngrok tunneling operations.

    Handles errors from:
    - Ngrok tunnel creation and lifecycle
    - API connectivity and availability
    - Authentication and token validation
    - Tunnel URL acquisition and management
    - Async operations and timeouts
    """

    def classify(self, error: Exception) -> ErrorClassification:
        """
        Classify an ngrok plugin error into category and severity.
        """
        error_str = str(error).lower()
        error_type = type(error).__name__

        # Ngrok not installed
        if self._is_ngrok_not_installed_error(error):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.CRITICAL,
                is_transient=False,
                can_retry=False,
                remediation_hint="Install ngrok CLI (pip install pyngrok or system install)",
                policy_gate_required=True,
                fallback_available=False,
            )

        # API unavailable
        if self._is_api_unavailable_error(error):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Check ngrok API status and network connectivity",
                policy_gate_required=False,
                fallback_available=False,
            )

        # Authentication failures
        if self._is_auth_failure_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify ngrok authentication token is valid and configured",
                policy_gate_required=True,
                fallback_available=False,
            )

        # Tunnel URL not available
        if self._is_tunnel_url_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Wait for tunnel to be fully established before accessing URL",
                policy_gate_required=False,
                fallback_available=False,
            )

        # Timeout errors during async operations
        if self._is_timeout_error(error):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Increase timeout or check ngrok API responsiveness",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Connection errors (aiohttp, network)
        if self._is_connection_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Check network connectivity to ngrok API",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Already running tunnel
        if self._is_already_running_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Stop existing tunnel before starting a new one",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Default: unexpected answer
        return ErrorClassification(
            category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Ngrok plugin error: {error_type}",
            policy_gate_required=False,
            fallback_available=True,
        )

    # Error detection methods
    def _is_ngrok_not_installed_error(self, error: Exception) -> bool:
        """Check if ngrok is not installed."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "ngrok not installed",
            "ngrok: command not found",
            "no such file or directory",
            "'ngrok' is not recognized",
            "filenotfounderror",
        ]
        return error_type == "FileNotFoundError" or any(
            kw in error_str for kw in keywords
        )

    def _is_api_unavailable_error(self, error: Exception) -> bool:
        """Check if ngrok API is unavailable."""
        error_str = str(error).lower()
        keywords = [
            "api unavailable",
            "api_unavailable",
            "service unavailable",
            "503",
            "ngrok unavailable",
            "connection failed",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_auth_failure_error(self, error: Exception) -> bool:
        """Check if error is authentication failure."""
        error_str = str(error).lower()
        keywords = [
            "authentication",
            "authentication failures",
            "invalid token",
            "unauthorized",
            "authentication failed",
            "invalid authtoken",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_tunnel_url_error(self, error: Exception) -> bool:
        """Check if error is tunnel URL related."""
        error_str = str(error).lower()
        keywords = [
            "tunnel_url none",
            "tunnel url is none",
            "tunnel url not available",
            "public_url none",
            "public url not set",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_timeout_error(self, error: Exception) -> bool:
        """Check if error is a timeout."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "timeout",
            "timed out",
            "asyncio.timeouterror",
        ]
        return error_type in ["TimeoutError", "asyncio.TimeoutError"] or any(
            kw in error_str for kw in keywords
        )

    def _is_connection_error(self, error: Exception) -> bool:
        """Check if error is a connection error."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "aiohttp",
            "connection",
            "network",
            "connection refused",
            "cannot connect",
            "unreachable",
        ]
        return "aiohttp" in error_type.lower() or any(
            kw in error_str for kw in keywords
        )

    def _is_already_running_error(self, error: Exception) -> bool:
        """Check if error indicates tunnel already running."""
        error_str = str(error).lower()
        keywords = [
            "already running",
            "tunnel already active",
            "tunnel already started",
            "process already exists",
        ]
        return any(kw in error_str for kw in keywords)
