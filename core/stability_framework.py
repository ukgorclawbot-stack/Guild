"""
Stability and Configurability Framework for AaroneousAutomationSuite Plugins

Provides unified error handling, resilience patterns, and configuration management
across all 71 plugins. Designed to handle unexpected answers gracefully while
maintaining federation contract compatibility.

Architecture:
- error_classifier: Categorize errors by type and severity
- resilience_engine: Retry logic, fallback patterns, circuit breakers
- config_manager: Centralized configuration with graceful defaults
- policy_gates: Integration with MyFortress policy framework
- observability_hooks: Lane D reliability metrics

Author: OpenCode Integration Framework
Date: March 28, 2026
License: Same as AAS
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Dict, List, Union
from abc import ABC, abstractmethod
import logging
import json
from datetime import datetime, timedelta
import hashlib

logger = logging.getLogger(__name__)


class ErrorSeverity(Enum):
    """Error severity levels for classification and policy routing"""

    CRITICAL = "critical"  # System failure, needs immediate intervention
    HIGH = "high"  # Significant degradation but recovery possible
    MEDIUM = "medium"  # Partial functionality loss, workaround available
    LOW = "low"  # Minor issue, no immediate impact
    INFO = "info"  # Informational, expected behavior


class ErrorCategory(Enum):
    """Error categories for classification and remediation routing"""

    UNEXPECTED_ANSWER = "unexpected_answer"  # Got answer but it's malformed/invalid
    MISSING_DEPENDENCY = "missing_dependency"  # Required service/resource unavailable
    POLICY_VIOLATION = "policy_violation"  # Violates MyFortress policy
    CONFIGURATION_ERROR = "configuration_error"  # Invalid or missing configuration
    TIMEOUT = "timeout"  # Operation exceeded time limit
    NETWORK = "network"  # Network connectivity issue
    AUTHENTICATION = "authentication"  # Auth failure or token issue
    RATE_LIMIT = "rate_limit"  # Rate limit exceeded
    UNKNOWN = "unknown"  # Uncategorized


@dataclass
class ErrorClassification:
    """Result of error analysis"""

    category: ErrorCategory
    severity: ErrorSeverity
    is_transient: bool
    can_retry: bool
    remediation_hint: str
    policy_gate_required: bool
    fallback_available: bool
    evidence: Dict[str, Any] = field(default_factory=dict)
    classified_at_utc: str = field(
        default_factory=lambda: datetime.utcnow().isoformat()
    )


@dataclass
class ResilienceConfig:
    """Configuration for resilience behavior"""

    max_retries: int = 3
    initial_backoff_seconds: float = 1.0
    max_backoff_seconds: float = 60.0
    backoff_multiplier: float = 2.0
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout_seconds: int = 300
    timeout_seconds: float = 30.0
    fallback_mode: str = (
        "graceful_degradation"  # graceful_degradation|fail_fast|queue_for_retry
    )
    enable_policy_gates: bool = True
    enable_observability: bool = True


@dataclass
class ConfigurationSchema:
    """Base schema for plugin configuration"""

    plugin_name: str
    version: str = "1.0.0"
    enabled: bool = True
    log_level: str = "INFO"
    resilience_config: ResilienceConfig = field(default_factory=ResilienceConfig)
    custom_config: Dict[str, Any] = field(default_factory=dict)
    created_at_utc: str = field(default_factory=lambda: datetime.utcnow().isoformat())


class ErrorClassifier(ABC):
    """Base class for error classification strategies"""

    @abstractmethod
    def classify(
        self, error: Exception, context: Dict[str, Any]
    ) -> ErrorClassification:
        """
        Classify an error and determine remediation strategy

        Args:
            error: The exception that occurred
            context: Additional context (function, args, previous attempts, etc)

        Returns:
            ErrorClassification with remediation guidance
        """
        pass


class DefaultErrorClassifier(ErrorClassifier):
    """Default error classifier for unexpected answers and common issues"""

    def __init__(self):
        self.classification_rules = {
            TypeError: (ErrorCategory.UNEXPECTED_ANSWER, ErrorSeverity.HIGH),
            ValueError: (ErrorCategory.UNEXPECTED_ANSWER, ErrorSeverity.MEDIUM),
            KeyError: (ErrorCategory.UNEXPECTED_ANSWER, ErrorSeverity.MEDIUM),
            AttributeError: (ErrorCategory.UNEXPECTED_ANSWER, ErrorSeverity.MEDIUM),
            TimeoutError: (ErrorCategory.TIMEOUT, ErrorSeverity.HIGH),
            ConnectionError: (ErrorCategory.NETWORK, ErrorSeverity.HIGH),
            PermissionError: (ErrorCategory.AUTHENTICATION, ErrorSeverity.HIGH),
        }

    def classify(
        self, error: Exception, context: Dict[str, Any] = None
    ) -> ErrorClassification:
        """Classify error and determine remediation"""
        # Ensure context is a dict
        if context is None:
            context = {}

        error_type = type(error).__name__
        category, severity = self.classification_rules.get(
            type(error), (ErrorCategory.UNKNOWN, ErrorSeverity.MEDIUM)
        )

        # Detect transient errors
        is_transient = self._is_transient(error, category)

        # Determine if retry is possible
        can_retry = is_transient and context.get("attempts", 0) < 3

        # Determine if fallback is available
        fallback_available = context.get("has_fallback", False)

        # Check if policy gate is needed
        policy_gate_required = severity in (ErrorSeverity.CRITICAL, ErrorSeverity.HIGH)

        # Generate remediation hint
        remediation_hint = self._generate_remediation_hint(
            category, severity, error, context
        )

        return ErrorClassification(
            category=category,
            severity=severity,
            is_transient=is_transient,
            can_retry=can_retry,
            remediation_hint=remediation_hint,
            policy_gate_required=policy_gate_required,
            fallback_available=fallback_available,
            evidence={
                "error_type": error_type,
                "error_message": str(error),
                "plugin": context.get("plugin_name"),
                "function": context.get("function_name"),
                "attempts": context.get("attempts", 0),
            },
        )

    def _is_transient(self, error: Exception, category: ErrorCategory) -> bool:
        """Determine if error is likely transient (can retry)"""
        transient_categories = {
            ErrorCategory.TIMEOUT,
            ErrorCategory.NETWORK,
            ErrorCategory.RATE_LIMIT,
        }
        return category in transient_categories

    def _generate_remediation_hint(
        self,
        category: ErrorCategory,
        severity: ErrorSeverity,
        error: Exception,
        context: Dict[str, Any],
    ) -> str:
        """Generate actionable remediation hint"""

        hints = {
            ErrorCategory.UNEXPECTED_ANSWER: f"Validate input/output schema for {context.get('function_name')}. "
            f"Expected answer format may have changed. Check plugin logs.",
            ErrorCategory.TIMEOUT: f"Operation timed out. Consider increasing timeout_seconds in config, "
            f"or check if {context.get('plugin_name')} service is responsive.",
            ErrorCategory.NETWORK: f"Network connectivity issue detected. Verify service endpoints are reachable. "
            f"Will retry with exponential backoff.",
            ErrorCategory.AUTHENTICATION: f"Authentication failed. Verify credentials in plugin configuration. "
            f"Check if tokens/passwords are still valid.",
            ErrorCategory.RATE_LIMIT: f"Rate limit exceeded. Implement request queuing or backoff strategy. "
            f"Check plugin documentation for rate limit guidance.",
            ErrorCategory.POLICY_VIOLATION: f"Operation violates configured policy. Review MyFortress policy gates. "
            f"May require security/policy approval.",
            ErrorCategory.UNKNOWN: f"Unexpected error: {str(error)}. Check plugin logs and error context. "
            f"May require manual investigation.",
        }

        hint = hints.get(category, "Unknown error - check logs for details")

        # Add context-specific suggestions
        if context.get("attempts", 0) > 1:
            hint += f" (Attempt {context.get('attempts')} of {context.get('max_retries', 3)})"

        return hint


class CircuitBreaker:
    """Simple circuit breaker for preventing cascading failures"""

    def __init__(self, failure_threshold: int = 5, timeout_seconds: int = 300):
        self.failure_threshold = failure_threshold
        self.timeout_seconds = timeout_seconds
        self.failure_count = 0
        self.last_failure_time = None
        self.is_open = False

    def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function through circuit breaker"""

        # Check if circuit should be reset
        if self.is_open and self._timeout_elapsed():
            self.is_open = False
            self.failure_count = 0
            logger.info("Circuit breaker reset (timeout elapsed)")

        # Fail fast if circuit is open
        if self.is_open:
            raise RuntimeError("Circuit breaker is OPEN - service unavailable")

        try:
            result = func(*args, **kwargs)
            self.failure_count = 0  # Reset on success
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = datetime.utcnow()

            if self.failure_count >= self.failure_threshold:
                self.is_open = True
                logger.error(
                    f"Circuit breaker OPENED after {self.failure_count} failures"
                )

            raise

    def _timeout_elapsed(self) -> bool:
        """Check if timeout has elapsed since last failure"""
        if not self.last_failure_time:
            return True
        elapsed = (datetime.utcnow() - self.last_failure_time).total_seconds()
        return elapsed >= self.timeout_seconds


class ResilienceEngine:
    """Handles retry logic, backoff, and fallback strategies"""

    def __init__(
        self, error_classifier: ErrorClassifier = None, config: ResilienceConfig = None
    ):
        self.classifier = error_classifier or DefaultErrorClassifier()
        self.config = config or ResilienceConfig()
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=self.config.circuit_breaker_threshold,
            timeout_seconds=self.config.circuit_breaker_timeout_seconds,
        )

    def execute_with_resilience(
        self,
        func: Callable,
        *args,
        context: Dict[str, Any] = None,
        fallback_func: Optional[Callable] = None,
        **kwargs,
    ) -> Any:
        """
        Execute function with resilience (retries, backoff, fallback)

        Args:
            func: Function to execute
            args: Positional arguments for func
            context: Context dict with plugin_name, function_name, etc
            fallback_func: Optional fallback function if main fails
            kwargs: Keyword arguments for func

        Returns:
            Result from func, or fallback, or raises with rich error context
        """
        context = context or {}
        attempt = 0
        last_error = None

        while attempt < self.config.max_retries:
            try:
                # Use circuit breaker to prevent cascading failures
                return self.circuit_breaker.call(func, *args, **kwargs)

            except Exception as e:
                last_error = e
                attempt += 1
                context["attempts"] = attempt
                context["has_fallback"] = fallback_func is not None

                # Classify error
                classification = self.classifier.classify(e, context)

                # Log classification
                logger.warning(
                    f"Error in {context.get('function_name')}: "
                    f"{classification.category.value} (severity: {classification.severity.value})"
                )

                # Check if we should retry
                if not classification.can_retry:
                    logger.error(
                        f"Error not retryable: {classification.remediation_hint}"
                    )
                    break

                # Try fallback before retrying
                if fallback_func and classification.fallback_available:
                    try:
                        logger.info(
                            f"Attempting fallback for {context.get('function_name')}"
                        )
                        return fallback_func(*args, **kwargs)
                    except Exception as fallback_error:
                        logger.error(f"Fallback failed: {fallback_error}")
                        last_error = fallback_error
                        break

                # Exponential backoff
                if attempt < self.config.max_retries:
                    backoff = min(
                        self.config.initial_backoff_seconds
                        * (self.config.backoff_multiplier ** (attempt - 1)),
                        self.config.max_backoff_seconds,
                    )
                    logger.info(
                        f"Retrying in {backoff}s... (attempt {attempt}/{self.config.max_retries})"
                    )
                    # Note: In production, use asyncio.sleep or threading for non-blocking waits
                    import time

                    time.sleep(backoff)

        # All retries exhausted
        logger.critical(
            f"All {attempt} retry attempts exhausted for {context.get('function_name')}"
        )

        if last_error:
            raise RuntimeError(
                f"Operation failed after {attempt} attempts: {str(last_error)}"
            ) from last_error
        else:
            raise RuntimeError(f"Operation failed: unknown error")


class ConfigurationManager:
    """Centralized configuration management for plugins"""

    def __init__(self):
        self.configs: Dict[str, ConfigurationSchema] = {}
        self.defaults: Dict[str, Any] = {}

    def register_plugin(
        self,
        plugin_name: str,
        default_config: Optional[ConfigurationSchema] = None,
        **defaults,
    ):
        """Register a plugin with its default configuration"""

        if default_config is None:
            default_config = ConfigurationSchema(plugin_name=plugin_name)

        self.configs[plugin_name] = default_config
        self.defaults[plugin_name] = defaults
        logger.info(f"Registered configuration for plugin: {plugin_name}")

    def load_config(
        self, plugin_name: str, override_config: Optional[Dict[str, Any]] = None
    ) -> ConfigurationSchema:
        """Load configuration with defaults and overrides"""

        if plugin_name not in self.configs:
            logger.warning(f"No registered config for {plugin_name}, using defaults")
            config = ConfigurationSchema(plugin_name=plugin_name)
        else:
            config = self.configs[plugin_name]

        # Apply overrides
        if override_config:
            for key, value in override_config.items():
                if hasattr(config, key):
                    setattr(config, key, value)

        return config

    def validate_config(self, config: ConfigurationSchema) -> tuple[bool, List[str]]:
        """Validate configuration against constraints"""

        errors = []

        # Validate resilience config
        if config.resilience_config.max_retries < 0:
            errors.append("max_retries must be >= 0")

        if config.resilience_config.timeout_seconds <= 0:
            errors.append("timeout_seconds must be > 0")

        if not config.plugin_name:
            errors.append("plugin_name is required")

        return len(errors) == 0, errors


class PolicyGate:
    """Integration with MyFortress policy framework (stub)"""

    def __init__(self, policy_endpoint: Optional[str] = None):
        self.policy_endpoint = policy_endpoint or "http://myfootress/policy"
        self.enabled = policy_endpoint is not None

    def check_policy(
        self, action: str, resource: str, context: Dict[str, Any]
    ) -> tuple[bool, Optional[str]]:
        """
        Check if action is allowed by policy

        Returns:
            (allowed, reason_if_denied)
        """

        if not self.enabled:
            return True, None

        # Stub: In production, call actual MyFortress endpoint
        logger.debug(f"Policy check: action={action}, resource={resource}")

        # For now, allow all with logging
        return True, None

    def request_approval(
        self,
        action: str,
        resource: str,
        severity: ErrorSeverity,
        context: Dict[str, Any],
    ) -> bool:
        """Request emergency approval for action (stub)"""

        if not self.enabled:
            return True

        logger.warning(
            f"Policy approval requested: action={action}, severity={severity.value}"
        )

        # Stub: In production, create approval request in MyFortress
        return True


# ============================================================================
# FACTORY FUNCTIONS FOR EASY PLUGIN INTEGRATION
# ============================================================================


def create_stable_plugin_wrapper(
    plugin_name: str,
    main_func: Callable,
    fallback_func: Optional[Callable] = None,
    config: Optional[ConfigurationSchema] = None,
    resilience_config: Optional[ResilienceConfig] = None,
) -> Callable:
    """
    Wrap a plugin function with stability features

    Usage:
        wrapped_func = create_stable_plugin_wrapper(
            "my_plugin",
            my_plugin_main_func,
            fallback_func=my_fallback,
        )
        result = wrapped_func(*args, **kwargs)
    """

    if config is None:
        config = ConfigurationSchema(plugin_name=plugin_name)
    if resilience_config is None:
        resilience_config = ResilienceConfig()

    config.resilience_config = resilience_config

    engine = ResilienceEngine(config=resilience_config)

    def wrapper(*args, **kwargs):
        return engine.execute_with_resilience(
            main_func,
            *args,
            context={
                "plugin_name": plugin_name,
                "function_name": getattr(main_func, "__name__", "unknown"),
            },
            fallback_func=fallback_func,
            **kwargs,
        )

    return wrapper


# ============================================================================
# OBSERVABILITY HOOKS FOR LANE D METRICS
# ============================================================================


@dataclass
class ObservabilityEvent:
    """Event for Lane D reliability metrics"""

    event_type: (
        str  # error_occurred, retry_attempted, fallback_used, recovery_successful
    )
    severity: ErrorSeverity
    plugin_name: str
    function_name: str
    category: ErrorCategory
    timestamp_utc: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type,
            "severity": self.severity.value,
            "plugin_name": self.plugin_name,
            "function_name": self.function_name,
            "category": self.category.value,
            "timestamp_utc": self.timestamp_utc,
            "metadata": self.metadata,
        }


class ObservabilityCollector:
    """Collects reliability metrics for Lane D analysis"""

    def __init__(self, enabled: bool = True):
        self.enabled = enabled
        self.events: List[ObservabilityEvent] = []

    def record_event(self, event: ObservabilityEvent):
        """Record an observability event"""
        if self.enabled:
            self.events.append(event)
            logger.debug(f"Observability event recorded: {event.event_type}")

    def export_for_lane_d(self) -> Dict[str, Any]:
        """Export metrics in Lane D format"""
        return {
            "total_events": len(self.events),
            "by_severity": self._group_by("severity"),
            "by_category": self._group_by("category"),
            "by_plugin": self._group_by("plugin_name"),
            "events": [e.to_dict() for e in self.events],
        }

    def _group_by(self, field: str) -> Dict[str, int]:
        """Group events by field"""
        groups = {}
        for event in self.events:
            value = getattr(event, field, None)
            if value:
                key = str(value)
                groups[key] = groups.get(key, 0) + 1
        return groups


# Global instances
_config_manager = ConfigurationManager()
_resilience_engine = ResilienceEngine()
_policy_gate = PolicyGate()
_observability_collector = ObservabilityCollector()


def get_config_manager() -> ConfigurationManager:
    """Get global configuration manager"""
    return _config_manager


def get_resilience_engine() -> ResilienceEngine:
    """Get global resilience engine"""
    return _resilience_engine


def get_policy_gate() -> PolicyGate:
    """Get global policy gate"""
    return _policy_gate


def get_observability_collector() -> ObservabilityCollector:
    """Get global observability collector"""
    return _observability_collector
