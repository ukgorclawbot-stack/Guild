"""Zyte API-specific error classification for stability framework."""

from typing import Dict, Any, Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorSeverity,
    ErrorCategory,
)
from loguru import logger


class ZyteAPIErrorClassifier(ErrorClassifier):
    """Custom error classifier for Zyte API and web scraping operations.

    Handles:
    - Zyte API authentication errors (invalid/missing API key)
    - Timeout and network connectivity issues
    - Rate limiting from Zyte or GitHub
    - Malformed API responses (UNEXPECTED_ANSWER)
    - Dependencies issues (AsyncClient missing)
    - HTML parsing failures
    """

    def classify(
        self, error: Exception, context: Optional[Dict[str, Any]] = None
    ) -> ErrorClassification:
        """Classify Zyte API errors with domain-specific logic.

        Args:
            error: The exception to classify
            context: Optional context dict with operation details (e.g., {'operation': 'zyte_fetch'})

        Returns:
            ErrorClassification with category, severity, and remediation
        """
        context = context or {}
        error_str = str(error)
        error_type = type(error).__name__
        operation = context.get("operation", "unknown")

        logger.debug(
            f"Classifying Zyte error: {error_type}: {error_str[:100]} | operation={operation}"
        )

        # ============================================================================
        # AUTHENTICATION / API KEY ERRORS
        # ============================================================================
        if self._is_authentication_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.AUTHENTICATION,
                severity=ErrorSeverity.CRITICAL,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify ZYTE_API_KEY is set and valid. Check API key has permissions for requested operations.",
                policy_gate_required=True,
                fallback_available=True,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # TIMEOUT / NETWORK ERRORS
        # ============================================================================
        if self._is_timeout_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Request timed out. Check network connectivity and Zyte service availability. Consider increasing timeout.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "operation": operation},
            )

        if self._is_network_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Network error detected. Verify connectivity, firewall rules, and proxy settings.",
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
                remediation_hint="Rate limit exceeded. Implement exponential backoff and reduce request parallelism.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # DEPENDENCY / IMPORT ERRORS
        # ============================================================================
        if self._is_dependency_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.MISSING_DEPENDENCY,
                severity=ErrorSeverity.CRITICAL,
                is_transient=False,
                can_retry=False,
                remediation_hint="Required dependency missing. Install with: pip install zyte-api",
                policy_gate_required=True,
                fallback_available=False,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # UNEXPECTED/MALFORMED RESPONSES (UNEXPECTED_ANSWER)
        # ============================================================================
        if self._is_malformed_response(error_str, error_type, context):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="API response format unexpected. Verify API response schema and retry.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "operation": operation},
            )

        # ============================================================================
        # HTML PARSING ERRORS
        # ============================================================================
        if self._is_parsing_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="HTML parsing failed. Target website structure may have changed.",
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
            remediation_hint=f"Zyte operation '{operation}' failed. Review error details and logs.",
            policy_gate_required=False,
            fallback_available=True,
            evidence={"error_type": error_type, "operation": operation},
        )

    # ============================================================================
    # PRIVATE DETECTION METHODS
    # ============================================================================

    def _is_authentication_error(self, error_str: str, error_type: str) -> bool:
        """Detect authentication/API key errors."""
        patterns = [
            "unauthorized",
            "invalid api key",
            "authentication",
            "403",
            "401",
            "credentials",
            "api key",
            "api_key",
            "apikey",
        ]
        error_lower = error_str.lower()
        return any(p in error_lower for p in patterns)

    def _is_timeout_error(self, error_str: str, error_type: str) -> bool:
        """Detect timeout errors."""
        patterns = [
            "timeout",
            "timed out",
            "request timeout",
            "deadline exceeded",
            "connection timeout",
        ]
        error_lower = error_str.lower()
        return (
            any(p in error_lower for p in patterns)
            or "asyncio.TimeoutError" in error_type
            or "TimeoutError" in error_type
        )

    def _is_network_error(self, error_str: str, error_type: str) -> bool:
        """Detect network connectivity errors."""
        patterns = [
            "connection refused",
            "connection reset",
            "connection aborted",
            "unreachable",
            "network",
            "dns",
            "nameresolution",
            "getaddrinfo",
            "certificate",
            "ssl",
            "tls",
        ]
        error_lower = error_str.lower()
        return (
            any(p in error_lower for p in patterns)
            or "ConnectionError" in error_type
            or "OSError" in error_type
            or "socket" in error_lower
        )

    def _is_rate_limit_error(self, error_str: str, error_type: str) -> bool:
        """Detect rate limit errors from Zyte or GitHub."""
        patterns = [
            "rate limit",
            "too many requests",
            "429",
            "x-ratelimit",
            "quota",
            "limited",
        ]
        error_lower = error_str.lower()
        return any(p in error_lower for p in patterns)

    def _is_dependency_error(self, error_str: str, error_type: str) -> bool:
        """Detect missing dependency errors."""
        patterns = [
            "importerror",
            "modulenotfounderror",
            "no module named",
            "cannot import",
            "asyncclient",
        ]
        error_lower = error_str.lower()
        return (
            any(p in error_lower for p in patterns)
            or "ImportError" in error_type
            or "ModuleNotFoundError" in error_type
        )

    def _is_malformed_response(
        self, error_str: str, error_type: str, context: Dict[str, Any]
    ) -> bool:
        """Detect malformed/unexpected API response errors."""
        patterns = [
            "keyerror",
            "typeerror",
            "attribute",
            "json",
            "response",
            "missing key",
        ]
        error_lower = error_str.lower()

        # Also check if we're in a response parsing operation
        operation = context.get("operation", "")
        is_response_op = operation in ["zyte_fetch", "github_metadata", "github_scrape"]

        return (
            any(p in error_lower for p in patterns) or "KeyError" in error_type
        ) and is_response_op

    def _is_parsing_error(self, error_str: str, error_type: str) -> bool:
        """Detect HTML/XML parsing errors."""
        patterns = [
            "beautifulsoup",
            "parse",
            "html",
            "xml",
            "selector",
            "find",
            "attributeerror",
        ]
        error_lower = error_str.lower()
        return any(p in error_lower for p in patterns) or "ParserError" in error_type


__all__ = ["ZyteAPIErrorClassifier"]
