"""
Hive Bridge Error Classifier - Domain-Specific Error Detection

Classifies errors from hive bridge operations into structured categories:
- Hub not available (most common - hub being None)
- Hive router missing or None attributes
- Event announcement and emit failures
- Data structure conversion failures (asdict conversion)
- Attribute errors from missing attributes
- Key errors from unexpected data structures
"""

from __future__ import annotations

from typing import Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
)


class HiveBridgeErrorClassifier(ErrorClassifier):
    """
    Domain-specific error classifier for hive bridge operations.

    Handles errors from:
    - Hub initialization and availability
    - Hive router connection and attribute access
    - Event announcement and broadcasting
    - Data serialization and conversion
    - Message routing and delivery
    - Bridge lifecycle management
    """

    def classify(self, error: Exception) -> ErrorClassification:
        """
        Classify a hive bridge error into category and severity.
        """
        error_str = str(error).lower()
        error_type = type(error).__name__

        # Hub not available (most common case)
        if self._is_hub_unavailable_error(error):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Ensure hub is initialized before bridge operations",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Hive router missing or None
        if self._is_router_missing_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify hive router is properly configured and available",
                policy_gate_required=True,
                fallback_available=True,
            )

        # Event emit/announce failures
        if self._is_event_emit_failure_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Check event structure and router connectivity",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Data conversion failures (asdict)
        if self._is_conversion_failure_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify data structure compatibility and class definitions",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Attribute error (missing attributes)
        if self._is_attribute_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Check object attributes and bridge component definitions",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Key error (unexpected data structure)
        if self._is_key_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify message structure and expected data keys",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Type error from silent failures
        if self._is_type_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Check data types and method signatures",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Default: unexpected answer
        return ErrorClassification(
            category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Hive bridge error: {error_type}",
            policy_gate_required=False,
            fallback_available=True,
        )

    # Error detection methods
    def _is_hub_unavailable_error(self, error: Exception) -> bool:
        """Check if error is from hub not being available."""
        error_str = str(error).lower()
        keywords = [
            "hub not available",
            "hub is none",
            "hub being none",
            "cannot connect to hub",
            "hub unavailable",
            "nonetype",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_router_missing_error(self, error: Exception) -> bool:
        """Check if error is from missing hive router."""
        error_str = str(error).lower()
        keywords = [
            "hive_router missing",
            "hive_router none",
            "router not found",
            "router missing",
            "router is none",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_event_emit_failure_error(self, error: Exception) -> bool:
        """Check if error is from event emit/announce failure."""
        error_str = str(error).lower()
        keywords = [
            "announce emit fails",
            "event emit",
            "announce failed",
            "emit failed",
            "broadcast failed",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_conversion_failure_error(self, error: Exception) -> bool:
        """Check if error is from data conversion failure."""
        error_str = str(error).lower()
        keywords = [
            "asdict conversion fails",
            "asdict",
            "dataclass",
            "conversion error",
            "cannot convert",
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

    def _is_key_error(self, error: Exception) -> bool:
        """Check if error is a key error."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        return error_type == "KeyError" or "keyerror" in error_str

    def _is_type_error(self, error: Exception) -> bool:
        """Check if error is a type error."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "type error",
            "unsupported operand",
            "object is not",
        ]
        return error_type == "TypeError" or any(kw in error_str for kw in keywords)
