"""Home Assistant-specific error classification for stability framework."""

from typing import Dict, Any, Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorSeverity,
    ErrorCategory,
)
from loguru import logger


class HomeAssistantErrorClassifier(ErrorClassifier):
    """Custom error classifier for Home Assistant API operations.

    Handles:
    - Home Assistant API authentication errors (invalid token)
    - Connection errors (HA server unavailable)
    - Timeout issues (slow responses)
    - Rate limiting from HA
    - Invalid entity/service requests
    - Malformed API responses
    """

    def classify(
        self, error: Exception, context: Optional[Dict[str, Any]] = None
    ) -> ErrorClassification:
        """Classify Home Assistant errors with domain-specific logic.

        Args:
            error: The exception to classify
            context: Optional context dict (operation, entity_id, service, etc.)

        Returns:
            ErrorClassification with category, severity, and remediation
        """
        context = context or {}
        error_str = str(error)
        error_type = type(error).__name__
        operation = context.get("operation", "unknown")

        logger.debug(
            f"Classifying HA error: {error_type}: {error_str[:100]} | operation={operation}"
        )

        # ============================================================================
        # AUTHENTICATION / TOKEN ERRORS
        # ============================================================================
        if self._is_authentication_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.AUTHENTICATION,
                severity=ErrorSeverity.CRITICAL,
                is_transient=False,
                can_retry=False,
                remediation_hint="Home Assistant token missing or invalid. Verify HOME_ASSISTANT_TOKEN env var and token permissions.",
                policy_gate_required=True,
                fallback_available=False,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # CONNECTION / NETWORK ERRORS
        # ============================================================================
        if self._is_connection_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Cannot connect to Home Assistant. Check if server is running and accessible.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # TIMEOUT ERRORS
        # ============================================================================
        if self._is_timeout_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Home Assistant request timed out. Server may be busy or slow. Consider increasing timeout.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # RATE LIMITING ERRORS
        # ============================================================================
        if self._is_rate_limit_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.RATE_LIMIT,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="Rate limit exceeded. Reduce request frequency and implement exponential backoff.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # INVALID REQUEST / ENTITY NOT FOUND
        # ============================================================================
        if self._is_invalid_request_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Invalid entity, service, or request format. Verify entity_id and service name in Home Assistant.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # MALFORMED RESPONSE
        # ============================================================================
        if self._is_malformed_response(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="Home Assistant returned unexpected response format. Verify API version compatibility.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # DEFAULT: Unknown/Generic error
        # ============================================================================
        return ErrorClassification(
            category=ErrorCategory.UNKNOWN,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Home Assistant operation '{operation}' failed. Review error logs and retry.",
            policy_gate_required=False,
            fallback_available=True,
            evidence={"error_type": error_type, "operation": operation},
        )

    # ============================================================================
    # PRIVATE DETECTION METHODS
    # ============================================================================

    def _is_authentication_error(self, error_str: str, error_type: str) -> bool:
        """Detect authentication/token errors."""
        patterns = [
            "unauthorized",
            "invalid token",
            "authentication",
            "401",
            "403",
            "forbidden",
            "permission",
            "token",
        ]
        error_lower = error_str.lower()
        return any(p in error_lower for p in patterns)

    def _is_connection_error(self, error_str: str, error_type: str) -> bool:
        """Detect connection/network errors."""
        patterns = [
            "connection refused",
            "connection reset",
            "cannot connect",
            "connection error",
            "refused",
            "unreachable",
            "localhost",
            "host not found",
            "dns",
            "resolve",
        ]
        error_lower = error_str.lower()
        return (
            any(p in error_lower for p in patterns)
            or "ConnectionError" in error_type
            or "OSError" in error_type
        )

    def _is_timeout_error(self, error_str: str, error_type: str) -> bool:
        """Detect timeout errors."""
        patterns = [
            "timeout",
            "timed out",
            "deadline exceeded",
            "request timeout",
        ]
        error_lower = error_str.lower()
        return any(p in error_lower for p in patterns) or "TimeoutError" in error_type

    def _is_rate_limit_error(self, error_str: str, error_type: str) -> bool:
        """Detect rate limiting errors."""
        patterns = [
            "rate limit",
            "too many requests",
            "429",
            "quota",
        ]
        error_lower = error_str.lower()
        return any(p in error_lower for p in patterns)

    def _is_invalid_request_error(self, error_str: str, error_type: str) -> bool:
        """Detect invalid entity/service errors."""
        patterns = [
            "not found",
            "invalid entity",
            "unknown service",
            "404",
            "no entity",
            "entity not found",
        ]
        error_lower = error_str.lower()
        return any(p in error_lower for p in patterns)

    def _is_malformed_response(self, error_str: str, error_type: str) -> bool:
        """Detect malformed response errors."""
        patterns = [
            "json",
            "parse",
            "keyerror",
            "typeerror",
            "attribute",
            "expected",
        ]
        error_lower = error_str.lower()
        return (
            any(p in error_lower for p in patterns)
            or "KeyError" in error_type
            or "ValueError" in error_type
        )


__all__ = ["HomeAssistantErrorClassifier"]
