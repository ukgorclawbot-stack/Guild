"""
Home Server Error Classifier - Domain-Specific Error Detection

Classifies errors from home server monitoring operations into structured categories:
- psutil import failures if library not installed
- Permission errors on restricted systems
- Timeout errors during CPU sampling
- Health check threshold flapping near 90% boundary
- Attribute errors from missing or unexpected data
"""

from __future__ import annotations

from typing import Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
)


class HomeServerErrorClassifier(ErrorClassifier):
    """
    Domain-specific error classifier for home server monitoring operations.

    Handles errors from:
    - System resource monitoring (CPU, memory, disk)
    - Process introspection with psutil
    - Health check calculations and thresholds
    - Permission-restricted system access
    - Resource availability and limits
    """

    def classify(self, error: Exception) -> ErrorClassification:
        """
        Classify a home server error into category and severity.
        """
        error_str = str(error).lower()
        error_type = type(error).__name__

        # psutil not installed
        if self._is_psutil_import_error(error):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.CRITICAL,
                is_transient=False,
                can_retry=False,
                remediation_hint="Install psutil (pip install psutil)",
                policy_gate_required=True,
                fallback_available=True,
            )

        # Permission errors on restricted systems
        if self._is_permission_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Run with appropriate permissions or disable restricted monitoring",
                policy_gate_required=True,
                fallback_available=True,
            )

        # Timeout during sampling
        if self._is_timeout_error(error):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="Increase sampling timeout or reduce monitoring frequency",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Health check threshold flapping
        if self._is_health_check_flap_error(error):
            return ErrorClassification(
                category=ErrorCategory.RATE_LIMIT,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="Adjust health check threshold or increase monitoring interval",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Attribute error (missing or unexpected data)
        if self._is_attribute_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Check system compatibility and psutil version",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Generic psutil errors
        if self._is_psutil_error(error):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Check system state and psutil operation status",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Default: unexpected answer
        return ErrorClassification(
            category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Home server error: {error_type}",
            policy_gate_required=False,
            fallback_available=True,
        )

    # Error detection methods
    def _is_psutil_import_error(self, error: Exception) -> bool:
        """Check if error is from psutil import failure."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "import error",
            "psutil",
            "no module named",
            "psutil not installed",
        ]
        return (
            error_type == "ImportError"
            or "psutil" in error_str
            or any(kw in error_str for kw in keywords)
        )

    def _is_permission_error(self, error: Exception) -> bool:
        """Check if error is a permission/access error."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "permission denied",
            "access denied",
            "operation not permitted",
            "permission error",
        ]
        return error_type == "PermissionError" or any(
            kw in error_str for kw in keywords
        )

    def _is_timeout_error(self, error: Exception) -> bool:
        """Check if error is a timeout."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "timeout",
            "timed out",
            "psutil timeout",
        ]
        return error_type == "TimeoutError" or any(kw in error_str for kw in keywords)

    def _is_health_check_flap_error(self, error: Exception) -> bool:
        """Check if error is health check threshold flapping."""
        error_str = str(error).lower()
        keywords = [
            "high resource detection",
            "health check flap",
            "threshold",
            "90%",
            "resource limit",
            "flapping",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_attribute_error(self, error: Exception) -> bool:
        """Check if error is an attribute error."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "has no attribute",
            "attribute error",
            "missing attribute",
        ]
        return error_type == "AttributeError" or any(kw in error_str for kw in keywords)

    def _is_psutil_error(self, error: Exception) -> bool:
        """Check if error is generic psutil error."""
        error_str = str(error).lower()
        keywords = [
            "psutil.error",
            "psutil error",
            "process not found",
            "no such process",
        ]
        return any(kw in error_str for kw in keywords)
