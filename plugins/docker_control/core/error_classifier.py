"""
Docker Control Error Classifier - Domain-Specific Error Detection

Classifies errors from Docker control operations into structured categories:
- Docker CLI not found or not installed
- Connection failures (daemon offline, connection refused)
- Timeout errors (long operations, service unavailable)
- Command execution failures (invalid commands, missing parameters)
- JSON parsing errors (corrupted output, invalid responses)
- Authentication and permission failures
"""

from __future__ import annotations

from typing import Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
)


class DockerControlErrorClassifier(ErrorClassifier):
    """
    Domain-specific error classifier for Docker control operations.

    Handles errors from:
    - Docker daemon connection and lifecycle
    - Container operations (create, start, stop, remove)
    - Image management
    - Network and volume operations
    - JSON response parsing
    """

    def classify(self, error: Exception) -> ErrorClassification:
        """
        Classify a Docker control error into category and severity.
        """
        error_str = str(error).lower()
        error_type = type(error).__name__

        # Docker daemon offline or not running
        if self._is_daemon_offline_error(error):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.CRITICAL,
                is_transient=True,
                can_retry=True,
                remediation_hint="Start Docker daemon (systemctl start docker or Docker Desktop)",
                policy_gate_required=False,
                fallback_available=False,
            )

        # Docker CLI not found
        if self._is_cli_not_found_error(error):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.CRITICAL,
                is_transient=False,
                can_retry=False,
                remediation_hint="Install Docker CLI or add to PATH",
                policy_gate_required=True,
                fallback_available=False,
            )

        # Connection failures to daemon
        if self._is_connection_failure_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Check Docker daemon status and network connectivity",
                policy_gate_required=False,
                fallback_available=False,
            )

        # Timeout errors on long operations
        if self._is_timeout_error(error):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Increase timeout or check Docker daemon performance",
                policy_gate_required=False,
                fallback_available=True,
            )

        # JSON parsing errors from Docker output
        if self._is_json_parse_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Check Docker daemon output format compatibility",
                policy_gate_required=True,
                fallback_available=True,
            )

        # Invalid command or missing parameters
        if self._is_invalid_command_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify Docker command syntax and required parameters",
                policy_gate_required=False,
                fallback_available=False,
            )

        # Authentication and permission failures
        if self._is_auth_failure_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Check Docker credentials and user permissions",
                policy_gate_required=True,
                fallback_available=False,
            )

        # Default: unexpected answer
        return ErrorClassification(
            category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Docker control error: {error_type}",
            policy_gate_required=False,
            fallback_available=True,
        )

    # Error detection methods
    def _is_daemon_offline_error(self, error: Exception) -> bool:
        """Check if error indicates Docker daemon is offline."""
        error_str = str(error).lower()
        keywords = [
            "daemon offline",
            "docker daemon",
            "cannot connect",
            "is the docker daemon running",
            "docker not running",
            "docker.sock",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_cli_not_found_error(self, error: Exception) -> bool:
        """Check if Docker CLI is not found."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "docker_cli_not_found",
            "docker: command not found",
            "no such file or directory",
            "'docker' is not recognized",
        ]
        return error_type == "FileNotFoundError" or any(
            kw in error_str for kw in keywords
        )

    def _is_connection_failure_error(self, error: Exception) -> bool:
        """Check if error is a connection failure."""
        error_str = str(error).lower()
        keywords = [
            "connection refused",
            "connection failed",
            "connection reset",
            "network unreachable",
            "cannot assign requested address",
            "connect: no such file or directory",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_timeout_error(self, error: Exception) -> bool:
        """Check if error is a timeout."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        return (
            "timeout" in error_str
            or "timed out" in error_str
            or error_type == "TimeoutError"
        )

    def _is_json_parse_error(self, error: Exception) -> bool:
        """Check if error is from JSON parsing."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "json parse",
            "json decode",
            "json.decoder",
            "invalid json",
            "expecting value",
        ]
        return error_type in ["JSONDecodeError", "ValueError"] or any(
            kw in error_str for kw in keywords
        )

    def _is_invalid_command_error(self, error: Exception) -> bool:
        """Check if error is from invalid command."""
        error_str = str(error).lower()
        keywords = [
            "invalid cmd",
            "unknown command",
            "unrecognized arguments",
            "missing parameters",
            "required parameter",
            "invalid syntax",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_auth_failure_error(self, error: Exception) -> bool:
        """Check if error is authentication or permission failure."""
        error_str = str(error).lower()
        keywords = [
            "authentication",
            "permission denied",
            "unauthorized",
            "access denied",
            "local agent auth",
            "denied while trying to connect",
        ]
        return any(kw in error_str for kw in keywords)
