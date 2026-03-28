"""
Game Automation Error Classifier - Domain-Specific Error Detection

Classifies errors from game automation operations into structured categories:
- Game not running (process/connection errors)
- State capture failures (timeout, parsing, format errors)
- Movement/control failures (invalid state, execution timeout)
- Trainer initialization/execution failures
- Action execution and classification failures
"""

from __future__ import annotations

from typing import Optional
from core.stability_framework import (
    ErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
)


class GameAutomationErrorClassifier(ErrorClassifier):
    """
    Domain-specific error classifier for game automation operations.

    Handles errors from:
    - Game state capture (screenshot, state parsing)
    - Movement control (locomotion, routing)
    - Trainer operations (initialization, execution)
    - Action execution and classification
    - Game process lifecycle
    """

    def classify(self, error: Exception) -> ErrorClassification:
        """
        Classify a game automation error into category and severity.
        """
        error_str = str(error).lower()
        error_type = type(error).__name__

        # Game process not running
        if self._is_game_not_running_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.CRITICAL,
                is_transient=False,
                can_retry=False,
                remediation_hint="Restart game process and reconnect",
                policy_gate_required=True,
                fallback_available=True,
            )

        # State capture failures (timeout, permission, format)
        if self._is_state_capture_error(error):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT
                if self._is_timeout_error(error)
                else ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Retry state capture operation",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Movement/control execution failures
        if self._is_movement_failure_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Verify target position is reachable",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Trainer initialization/execution failures
        if self._is_trainer_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK
                if self._is_connection_error(error)
                else ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                can_retry=False,
                remediation_hint="Verify trainer configuration and resources",
                policy_gate_required=True,
                fallback_available=True,
            )

        # Action execution/classification failures
        if self._is_action_execution_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                can_retry=True,
                remediation_hint="Retry action execution",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Timeout errors (generic)
        if self._is_timeout_error(error):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Increase timeout or retry operation",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Connection/network errors
        if self._is_connection_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                can_retry=True,
                remediation_hint="Check network connectivity and retry",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Invalid game state
        if self._is_invalid_state_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                can_retry=False,
                remediation_hint="Wait for game state change and retry",
                policy_gate_required=False,
                fallback_available=True,
            )

        # Default: unexpected answer
        return ErrorClassification(
            category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            can_retry=True,
            remediation_hint=f"Game automation error: {error_type}",
            policy_gate_required=False,
            fallback_available=True,
        )

        # State capture failures (timeout, permission, format)
        if self._is_state_capture_error(error):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT
                if self._is_timeout_error(error)
                else ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                description="Game state capture failed (timeout, parsing, or permission error)",
            )

        # Movement/control execution failures
        if self._is_movement_failure_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                description="Movement or game control execution failed",
            )

        # Trainer initialization/execution failures
        if self._is_trainer_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK
                if self._is_connection_error(error)
                else ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.HIGH,
                is_transient=False,
                description="Trainer initialization or execution failed",
            )

        # Action execution/classification failures
        if self._is_action_execution_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=True,
                description="Action execution or classification failed",
            )

        # Timeout errors (generic)
        if self._is_timeout_error(error):
            return ErrorClassification(
                category=ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                description="Operation timed out",
            )

        # Connection/network errors
        if self._is_connection_error(error):
            return ErrorClassification(
                category=ErrorCategory.NETWORK,
                severity=ErrorSeverity.HIGH,
                is_transient=True,
                description="Network or connection error",
            )

        # Invalid game state
        if self._is_invalid_state_error(error):
            return ErrorClassification(
                category=ErrorCategory.UNEXPECTED_ANSWER,
                severity=ErrorSeverity.MEDIUM,
                is_transient=False,
                description="Game is in invalid state for operation",
            )

        # Default: unexpected answer
        return ErrorClassification(
            category=ErrorCategory.UNEXPECTED_ANSWER,
            severity=ErrorSeverity.MEDIUM,
            is_transient=True,
            description=f"Game automation error: {error_type}",
        )

    # Error detection methods
    def _is_game_not_running_error(self, error: Exception) -> bool:
        """Check if error indicates game is not running."""
        error_str = str(error).lower()
        keywords = [
            "game not running",
            "game closed",
            "process not found",
            "game window not found",
            "connection refused",
            "game process exited",
            "cannot connect to game",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_state_capture_error(self, error: Exception) -> bool:
        """Check if error is state capture related."""
        error_str = str(error).lower()
        keywords = [
            "capture",
            "screenshot",
            "state",
            "parse",
            "json",
            "decode",
            "permission denied",
            "access denied",
            "invalid format",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_movement_failure_error(self, error: Exception) -> bool:
        """Check if error is movement/control execution failure."""
        error_str = str(error).lower()
        keywords = [
            "move",
            "movement",
            "locomotion",
            "route",
            "navigation",
            "waypoint",
            "path",
            "invalid position",
            "out of bounds",
            "unreachable",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_trainer_error(self, error: Exception) -> bool:
        """Check if error is trainer-related."""
        error_str = str(error).lower()
        keywords = [
            "trainer",
            "calibration",
            "training",
            "maelstrom",
            "coach",
            "model",
            "initialization",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_action_execution_error(self, error: Exception) -> bool:
        """Check if error is action execution/classification failure."""
        error_str = str(error).lower()
        keywords = [
            "action",
            "execute",
            "classify",
            "command",
            "input",
            "key press",
            "interaction",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_invalid_state_error(self, error: Exception) -> bool:
        """Check if error indicates invalid game state."""
        error_str = str(error).lower()
        keywords = [
            "invalid state",
            "state error",
            "not in valid state",
            "prerequisite",
            "cannot perform",
            "invalid operation",
        ]
        return any(kw in error_str for kw in keywords)

    def _is_timeout_error(self, error: Exception) -> bool:
        """Check if error is a timeout."""
        error_str = str(error).lower()
        return "timeout" in error_str or "timed out" in error_str

    def _is_connection_error(self, error: Exception) -> bool:
        """Check if error is a connection/network error."""
        error_str = str(error).lower()
        keywords = [
            "connection",
            "connect",
            "refused",
            "network",
            "socket",
            "unreachable",
            "offline",
        ]
        return any(kw in error_str for kw in keywords)
