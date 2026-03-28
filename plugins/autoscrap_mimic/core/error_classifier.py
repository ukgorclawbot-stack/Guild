"""AutoScrap web scraping-specific error classification for stability framework."""

from typing import Dict, Any, Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorSeverity,
    ErrorCategory,
)
from loguru import logger


class AutoScrapErrorClassifier(ErrorClassifier):
    """Custom error classifier for AutoScrap web scraping operations.

    Handles:
    - HTTP request errors (timeouts, connection errors, status codes)
    - HTML parsing errors (malformed HTML, BeautifulSoup failures)
    - Rate limiting and blocking (429, 403, robots.txt)
    - URL validation and encoding errors
    - Content extraction failures
    """

    def classify(
        self, error: Exception, context: Optional[Dict[str, Any]] = None
    ) -> ErrorClassification:
        """Classify web scraping errors with domain-specific logic.

        Args:
            error: The exception to classify
            context: Optional context dict (url, operation, status_code, etc.)

        Returns:
            ErrorClassification with category, severity, and remediation
        """
        context = context or {}
        error_str = str(error)
        error_type = type(error).__name__
        operation = context.get("operation", "scrape_url")
        url = context.get("url", "unknown")

        logger.debug(
            f"Classifying scraping error: {error_type}: {error_str[:100]} | url={url}"
        )

        # ============================================================================
        # AUTHENTICATION / BLOCKING ERRORS
        # ============================================================================
        if self._is_blocking_error(error_str, error_type, context):
            return ErrorClassification(
                category=ErrorCategory.AUTHENTICATION,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Website is blocking requests. Try changing User-Agent, using proxy, or adding delays between requests.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "url": url, "operation": operation},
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
                remediation_hint="Network connection failed. Check internet connectivity and URL accessibility.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "url": url, "operation": operation},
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
                remediation_hint="Request timed out. Website may be slow or unresponsive. Consider increasing timeout or retrying.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "url": url, "operation": operation},
            )

        # ============================================================================
        # RATE LIMITING ERRORS
        # ============================================================================
        if self._is_rate_limit_error(error_str, error_type, context):
            return ErrorClassification(
                category=ErrorCategory.RATE_LIMIT,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="Rate limit exceeded. Reduce request frequency, add delays, or use proxy rotation.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "url": url, "operation": operation},
            )

        # ============================================================================
        # INVALID URL / FORMAT ERRORS
        # ============================================================================
        if self._is_invalid_url_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Invalid or malformed URL. Verify URL syntax and accessibility.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "url": url, "operation": operation},
            )

        # ============================================================================
        # HTML PARSING / EXTRACTION ERRORS
        # ============================================================================
        if self._is_parsing_error(error_str, error_type):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="HTML parsing failed. Website structure may have changed. Try retrying or updating extraction patterns.",
                policy_gate_required=False,
                fallback_available=True,
                evidence={"error_type": error_type, "url": url, "operation": operation},
            )

        # ============================================================================
        # HTTP ERROR RESPONSES
        # ============================================================================
        if self._is_http_error(error_str, error_type, context):
            status_code = context.get("status_code")
            if status_code == 404:
                return ErrorClassification(
                    category=ErrorCategory.UNEXPECTED_ANSWER,
                    severity=ErrorSeverity.MEDIUM,
                    is_transient=False,
                    can_retry=False,
                    remediation_hint="Page not found (404). URL may be invalid or resource was deleted.",
                    policy_gate_required=False,
                    fallback_available=True,
                    evidence={"status_code": 404, "url": url},
                )
            elif status_code in [500, 502, 503, 504]:
                return ErrorClassification(
                    category=ErrorCategory.NETWORK,
                    severity=ErrorSeverity.HIGH,
                    is_transient=True,
                    can_retry=True,
                    remediation_hint="Server error. Website may be temporarily unavailable. Retry after waiting.",
                    policy_gate_required=False,
                    fallback_available=True,
                    evidence={"status_code": status_code, "url": url},
                )
            else:
                return ErrorClassification(
                    category=ErrorCategory.UNEXPECTED_ANSWER,
                    severity=ErrorSeverity.MEDIUM,
                    is_transient=True,
                    can_retry=True,
                    remediation_hint=f"HTTP {status_code} error. Check request and website status.",
                    policy_gate_required=False,
                    fallback_available=True,
                    evidence={"status_code": status_code, "url": url},
                )

        # ============================================================================
        # DEFAULT: Unknown/Generic error
        # ============================================================================
        return ErrorClassification(
            category=ErrorCategory.UNKNOWN,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Web scraping operation '{operation}' failed. Review error logs and retry.",
            policy_gate_required=False,
            fallback_available=True,
            evidence={"error_type": error_type, "url": url, "operation": operation},
        )

    # ============================================================================
    # PRIVATE DETECTION METHODS
    # ============================================================================

    def _is_blocking_error(
        self, error_str: str, error_type: str, context: Dict[str, Any]
    ) -> bool:
        """Detect website blocking errors (403, robots.txt, captcha, etc.)."""
        status_code = context.get("status_code")
        patterns = [
            "403",
            "forbidden",
            "blocked",
            "captcha",
            "robot",
            "access denied",
            "cloudflare",
            "403 forbidden",
        ]
        error_lower = error_str.lower()
        return status_code == 403 or any(p in error_lower for p in patterns)

    def _is_connection_error(self, error_str: str, error_type: str) -> bool:
        """Detect connection/network errors."""
        patterns = [
            "connection",
            "refused",
            "reset",
            "unreachable",
            "host not found",
            "dns",
            "resolve",
            "socket",
            "getaddrinfo",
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
            "deadline",
            "exceeded",
        ]
        error_lower = error_str.lower()
        return any(p in error_lower for p in patterns) or "TimeoutError" in error_type

    def _is_rate_limit_error(
        self, error_str: str, error_type: str, context: Dict[str, Any]
    ) -> bool:
        """Detect rate limiting errors."""
        status_code = context.get("status_code")
        patterns = [
            "rate limit",
            "too many requests",
            "429",
            "quota",
            "429 too many",
        ]
        error_lower = error_str.lower()
        return status_code == 429 or any(p in error_lower for p in patterns)

    def _is_invalid_url_error(self, error_str: str, error_type: str) -> bool:
        """Detect invalid URL errors."""
        patterns = [
            "invalid url",
            "malformed url",
            "invalid scheme",
            "bad url",
            "url error",
            "urlopen",
        ]
        error_lower = error_str.lower()
        return (
            any(p in error_lower for p in patterns)
            or "ValueError" in error_type
            and "url" in error_lower
        )

    def _is_parsing_error(self, error_str: str, error_type: str) -> bool:
        """Detect HTML parsing/extraction errors."""
        patterns = [
            "parse",
            "parsing",
            "beautifulsoup",
            "html",
            "extract",
            "selector",
            "css",
            "xpath",
            "no such element",
            "element not found",
        ]
        error_lower = error_str.lower()
        return (
            any(p in error_lower for p in patterns)
            or "KeyError" in error_type
            or "AttributeError" in error_type
        )

    def _is_http_error(
        self, error_str: str, error_type: str, context: Dict[str, Any]
    ) -> bool:
        """Detect HTTP error responses."""
        status_code = context.get("status_code")
        patterns = [
            "http",
            "status",
            "response",
        ]
        error_lower = error_str.lower()
        return status_code is not None or any(p in error_lower for p in patterns)


__all__ = ["AutoScrapErrorClassifier"]
