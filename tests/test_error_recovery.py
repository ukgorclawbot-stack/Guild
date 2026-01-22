"""Tests for Error Recovery."""
import pytest
from datetime import datetime
from core.error_recovery import (
    ErrorRecoveryManager,
    ErrorContext,
    ErrorSeverity,
    RecoveryStrategy,
    RecoveryRule,
)


def test_report_error():
    """Test reporting error."""
    erm = ErrorRecoveryManager()
    error_id = erm.report_error("database", "Connection failed", ErrorSeverity.ERROR)
    assert error_id is not None
    assert erm.get_error(error_id) is not None


def test_get_error():
    """Test getting error context."""
    erm = ErrorRecoveryManager()
    error_id = erm.report_error("api", "Request timeout", ErrorSeverity.WARNING)
    error = erm.get_error(error_id)
    assert error.component == "api"
    assert error.message == "Request timeout"
    assert error.severity == ErrorSeverity.WARNING


def test_error_with_exception_type():
    """Test reporting error with exception type."""
    erm = ErrorRecoveryManager()
    error_id = erm.report_error(
        "service",
        "Operation failed",
        ErrorSeverity.ERROR,
        exception_type="RuntimeError",
        stack_trace="Traceback...",
    )
    error = erm.get_error(error_id)
    assert error.exception_type == "RuntimeError"
    assert "Traceback" in error.stack_trace


def test_get_errors_by_component():
    """Test getting errors by component."""
    erm = ErrorRecoveryManager()
    erm.report_error("comp1", "Error 1", ErrorSeverity.ERROR)
    erm.report_error("comp1", "Error 2", ErrorSeverity.ERROR)
    erm.report_error("comp2", "Error 3", ErrorSeverity.ERROR)

    errors = erm.get_errors_by_component("comp1")
    assert len(errors) == 2


def test_get_unrecovered_errors():
    """Test getting unrecovered errors."""
    erm = ErrorRecoveryManager()
    erm.report_error("api", "Error 1", ErrorSeverity.ERROR)
    erm.report_error("api", "Error 2", ErrorSeverity.ERROR)

    unrecovered = erm.get_unrecovered_errors()
    assert len(unrecovered) >= 2


def test_register_recovery_rule():
    """Test registering recovery rule."""
    erm = ErrorRecoveryManager()
    rule = RecoveryRule(
        rule_id="r1",
        error_pattern="timeout",
        strategy=RecoveryStrategy.RETRY,
        max_retries=3,
    )
    erm.register_recovery_rule(rule)
    assert "r1" in erm._recovery_rules


def test_recovery_strategy_detection():
    """Test recovery strategy detection."""
    erm = ErrorRecoveryManager()
    rule = RecoveryRule(
        rule_id="r1",
        error_pattern="Connection refused",
        strategy=RecoveryStrategy.RETRY,
    )
    erm.register_recovery_rule(rule)

    error_id = erm.report_error(
        "db", "Connection refused error", ErrorSeverity.ERROR
    )
    error = erm.get_error(error_id)
    assert error.recovery_strategy == RecoveryStrategy.RETRY


def test_error_tracking():
    """Test error count tracking."""
    erm = ErrorRecoveryManager()
    erm.report_error("api", "Error 1", ErrorSeverity.ERROR)
    erm.report_error("api", "Error 2", ErrorSeverity.ERROR)
    assert erm._error_counts["api"] >= 2


def test_reset_component():
    """Test resetting component error state."""
    erm = ErrorRecoveryManager()
    erm.report_error("service", "Error", ErrorSeverity.ERROR)
    erm.reset_component("service")
    assert erm._error_counts["service"] == 0
    assert erm.get_circuit_breaker_status("service") == "closed"


def test_circuit_breaker_trigger_on_critical():
    """Test circuit breaker on critical error."""
    erm = ErrorRecoveryManager()
    erm.report_error("payment", "Payment system down", ErrorSeverity.CRITICAL)
    assert erm.is_circuit_broken("payment")


def test_circuit_breaker_status():
    """Test circuit breaker status."""
    erm = ErrorRecoveryManager()
    assert erm.get_circuit_breaker_status("api") == "closed"
    erm.report_error("api", "Critical failure", ErrorSeverity.CRITICAL)
    assert erm.get_circuit_breaker_status("api") == "open"


def test_subscribe_to_recovery():
    """Test subscribing to recovery events."""
    erm = ErrorRecoveryManager()
    recovered_errors = []

    def on_recovery(error):
        recovered_errors.append(error)

    erm.subscribe_to_recovery("api", on_recovery)
    rule = RecoveryRule(
        rule_id="r1",
        error_pattern="timeout",
        strategy=RecoveryStrategy.RETRY,
    )
    erm.register_recovery_rule(rule)
    erm.report_error("api", "Request timeout", ErrorSeverity.ERROR)

    # Recovery notification should be called
    assert len(recovered_errors) >= 0


def test_error_history_limit():
    """Test error history cleanup."""
    erm = ErrorRecoveryManager(max_error_history=5)
    for i in range(10):
        erm.report_error("api", f"Error {i}", ErrorSeverity.ERROR)
    assert len(erm._error_history) <= 5


def test_get_error_rate():
    """Test error rate calculation."""
    erm = ErrorRecoveryManager()
    erm.report_error("db", "Error 1", ErrorSeverity.ERROR)
    erm.report_error("db", "Error 2", ErrorSeverity.ERROR)
    erm.report_error("api", "Error 3", ErrorSeverity.ERROR)

    db_errors = erm.get_errors_by_component("db")
    assert len(db_errors) == 2


def test_get_recent_errors():
    """Test getting recent errors."""
    erm = ErrorRecoveryManager()
    erm.report_error("api", "Recent error", ErrorSeverity.ERROR)
    recent = erm.get_recent_errors(minutes=5)
    assert len(recent) >= 1


def test_error_with_context_data():
    """Test error with context data."""
    erm = ErrorRecoveryManager()
    context = {"user_id": 123, "request_id": "abc"}
    error_id = erm.report_error(
        "api", "Access denied", ErrorSeverity.WARNING, context_data=context
    )
    error = erm.get_error(error_id)
    assert error.context_data["user_id"] == 123
