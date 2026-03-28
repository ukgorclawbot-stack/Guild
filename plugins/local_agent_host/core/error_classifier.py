"""
Local Agent Host Error Classifier - Domain-Specific Error Detection

Classifies errors from local agent host operations into structured categories:
- Server startup failures (port conflicts, dependencies)
- Process/thread lifecycle errors
- Configuration/loading errors
- Server shutdown/cleanup errors
- Connection/communication errors
"""

from __future__ import annotations

from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
)


class LocalAgentHostErrorClassifier(ErrorClassifier):
    """
    Domain-specific error classifier for local agent host operations.

    Handles errors from:
    - Server startup and initialization
    - Port binding and address reuse
    - Thread lifecycle management
    - Configuration loading
    - Server shutdown and cleanup
    - HTTP/WebSocket communication
    """

    def classify(self, error: Exception) -> ErrorClassification:
        """Classify a local agent host error."""
        error_str = str(error).lower()
        error_type = type(error).__name__

        # Port/binding errors (transient - may resolve if port is freed)
        if self._is_port_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Wait for port to be freed or change port configuration",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Dependency import failures (non-transient - needs fix)
        if self._is_dependency_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.CRITICAL,
                is_transient=False,
                can_retry=False,
                remediation_hint="Install missing dependencies (uvicorn, etc.)",
                policy_gate_required=True,
                fallback_available=True,
            )

        # Configuration/file loading errors
        if self._is_config_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Check configuration file and paths",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Thread/process errors
        if self._is_thread_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Retry server startup, check system resources",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Timeout/shutdown errors
        if self._is_timeout_error(error):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="Increase shutdown timeout or force stop",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Connection/communication errors
        if self._is_connection_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="Check server status and connectivity",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Default: unexpected
        return ErrorClassification(
            category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Local agent host error: {error_type}",
            policy_gate_required=False,
            fallback_available=True,
        )

    # Error detection methods
    def _is_port_error(self, error: Exception) -> bool:
        """Check if error is port binding related."""
        error_str = str(error).lower()
        keywords = [
            "address already in use",
            "port.*already in use",
            "bind",
            "port",
            "cannot assign",
            "connection refused",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_dependency_error(self, error: Exception) -> bool:
        """Check if error is missing dependency."""
        error_str = str(error).lower()
        keywords = [
            "import",
            "module not found",
            "no module",
            "cannot import",
            "dependency",
            "uvicorn",
            "fastapi",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_config_error(self, error: Exception) -> bool:
        """Check if error is configuration related."""
        error_str = str(error).lower()
        keywords = [
            "config",
            "configuration",
            "file not found",
            "load_config",
            "parse",
            "invalid config",
            "path",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_thread_error(self, error: Exception) -> bool:
        """Check if error is thread/process related."""
        error_str = str(error).lower()
        keywords = [
            "thread",
            "process",
            "daemon",
            "resource",
            "memory",
            "startup",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_timeout_error(self, error: Exception) -> bool:
        """Check if error is timeout."""
        error_str = str(error).lower()
        return "timeout" in error_str

    def _is_connection_error(self, error: Exception) -> bool:
        """Check if error is connection/communication related."""
        error_str = str(error).lower()
        keywords = [
            "connection",
            "socket",
            "http",
            "websocket",
            "unreachable",
        ]
        return any(kw in error_str for kw in keywords)
