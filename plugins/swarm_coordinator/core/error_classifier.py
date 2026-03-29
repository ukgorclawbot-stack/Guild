"""
Swarm Coordinator Error Classifier - Domain-Specific Error Detection

Classifies errors from swarm coordination operations into structured categories:
- Distributed mesh not available (most common)
- Orchestrator None or missing attributes
- Validation errors on missing required parameters (name, capabilities, workflow_id)
- Attribute errors from chain navigation failures
- Workflow lookup failures
- Hub attribute chain navigation errors
"""

from __future__ import annotations

from typing import Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
)


class SwarmCoordinatorErrorClassifier(ErrorClassifier):
    """
    Domain-specific error classifier for swarm coordination operations.

    Handles errors from:
    - Distributed mesh initialization and availability
    - Orchestrator connection and attribute access
    - Workflow validation and lookup
    - Swarm capability management
    - Hub attribute chain navigation
    - Coordination message routing
    """

    def classify(self, error: Exception) -> ErrorClassification:
        """
        Classify a swarm coordinator error into category and severity.
        """
        error_str = str(error).lower()
        error_type = type(error).__name__

        # Distributed mesh not available (most common)
        if self._is_mesh_unavailable_error(error):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Ensure distributed mesh is initialized and available",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Orchestrator None or missing
        if self._is_orchestrator_missing_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify orchestrator is properly configured and initialized",
                policy_gate_required=True,
                fallback_available=False,
            )

        # Required parameter missing
        if self._is_missing_parameter_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Provide all required parameters (name, required_capabilities, workflow_id)",
                policy_gate_required=False,
                fallback_available=False,
            )

        # Workflow lookup failure
        if self._is_workflow_lookup_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Verify workflow exists and is accessible in the mesh",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Attribute error from chain navigation
        if self._is_attribute_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Check hub attribute chain and component initialization",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Validation error
        if self._is_validation_error(error):
            return ErrorClassification(
                category=ErrorCategory.CONFIGURATION_ERROR,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Check coordination parameters and validation rules",
                policy_gate_required=False,
                fallback_available=False,
            )

        # Type error from invalid operations
        if self._is_type_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify data types and operation compatibility",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Default: unexpected answer
        return ErrorClassification(
            category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Swarm coordinator error: {error_type}",
            policy_gate_required=False,
            fallback_available=True,
        )

    # Error detection methods
    def _is_mesh_unavailable_error(self, error: Exception) -> bool:
        """Check if error is from distributed mesh not available."""
        error_str = str(error).lower()
        keywords = [
            "distributed mesh not available",
            "mesh unavailable",
            "mesh not available",
            "mesh is none",
            "cannot connect to mesh",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_orchestrator_missing_error(self, error: Exception) -> bool:
        """Check if error is from orchestrator missing or None."""
        error_str = str(error).lower()
        keywords = [
            "orchestrator none",
            "orchestrator missing",
            "orchestrator is none",
            "orchestrator not found",
            "orchestrator unavailable",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_missing_parameter_error(self, error: Exception) -> bool:
        """Check if error is from missing required parameter."""
        error_str = str(error).lower()
        keywords = [
            "name required",
            "required_capabilities required",
            "workflow_id required",
            "missing parameter",
            "required parameter",
            "missing required",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_workflow_lookup_error(self, error: Exception) -> bool:
        """Check if error is from workflow lookup failure."""
        error_str = str(error).lower()
        keywords = [
            "workflow lookup fails",
            "lookup chain failure",
            "workflow not found",
            "cannot find workflow",
            "workflow unavailable",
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

    def _is_validation_error(self, error: Exception) -> bool:
        """Check if error is a validation error."""
        error_str = str(error).lower()
        error_type = type(error).__name__
        keywords = [
            "validation",
            "validationerror",
            "invalid",
        ]
        return error_type == "ValidationError" or any(
            kw in error_str for kw in keywords
        )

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
