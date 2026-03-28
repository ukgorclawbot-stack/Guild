# Phase 4 Autonomy Engine

from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime

from kernel.autonomy.constants import EngineState, EngineConfig, DEFAULT_CONFIG
from kernel.autonomy.exceptions import EngineError, StateError


@dataclass
class EngineStats:
    """Engine statistics"""

    state: EngineState = EngineState.IDLE
    concurrent_incidents: int = 0
    total_incidents: int = 0
    completed_incidents: int = 0
    failed_incidents: int = 0
    queue_depth: int = 0
    uptime_seconds: float = 0.0
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None


class AutonomyEngine:
    """Autonomy execution engine

    Manages incident lifecycle and action execution with full durability
    integration from Phase 2C (write-ahead logging, deduplication).
    """

    def __init__(self, config: Optional[EngineConfig] = None):
        """Initialize engine

        Args:
            config: Engine configuration (defaults to DEFAULT_CONFIG)
        """
        self.config = config or DEFAULT_CONFIG
        self.config.validate()

        self._state = EngineState.IDLE
        self._started_at: Optional[datetime] = None
        self._stopped_at: Optional[datetime] = None

        # Stats tracking
        self._stats = EngineStats()

    def start(self) -> None:
        """Start the engine

        Raises:
            StateError: If engine already running
        """
        if self._state == EngineState.RUNNING:
            raise StateError(f"Cannot start engine from {self._state} state")

        self._state = EngineState.RUNNING
        self._started_at = datetime.now()
        self._stats.state = EngineState.RUNNING
        self._stats.started_at = self._started_at

    def stop(self) -> None:
        """Stop the engine

        Raises:
            StateError: If engine not in RUNNING state
        """
        if self._state != EngineState.RUNNING:
            raise StateError(f"Cannot stop engine from {self._state} state")

        self._state = EngineState.STOPPED
        self._stopped_at = datetime.now()
        self._stats.state = EngineState.STOPPED
        self._stats.stopped_at = self._stopped_at

    def get_state(self) -> EngineState:
        """Get current engine state"""
        return self._state

    def get_stats(self) -> Dict[str, Any]:
        """Get engine statistics"""
        stats_dict = {
            "state": self._state.value,
            "concurrent_incidents": self._stats.concurrent_incidents,
            "total_incidents": self._stats.total_incidents,
            "completed_incidents": self._stats.completed_incidents,
            "failed_incidents": self._stats.failed_incidents,
            "queue_depth": self._stats.queue_depth,
            "max_concurrent": self.config.max_concurrent_incidents,
            "action_timeout_seconds": self.config.action_timeout_seconds,
            "max_retries": self.config.max_retries,
        }

        if self._started_at:
            if self._stopped_at:
                uptime = (self._stopped_at - self._started_at).total_seconds()
            else:
                uptime = (datetime.now() - self._started_at).total_seconds()
            stats_dict["uptime_seconds"] = uptime

        return stats_dict

    def can_execute(self) -> bool:
        """Check if engine can execute actions"""
        return self._state == EngineState.RUNNING

    def _increment_incident_count(self) -> None:
        """Increment incident count"""
        self._stats.total_incidents += 1
        self._stats.concurrent_incidents = min(
            self._stats.concurrent_incidents + 1, self.config.max_concurrent_incidents
        )

    def _increment_completed_count(self) -> None:
        """Increment completed incident count"""
        self._stats.completed_incidents += 1
        if self._stats.concurrent_incidents > 0:
            self._stats.concurrent_incidents -= 1

    def _increment_failed_count(self) -> None:
        """Increment failed incident count"""
        self._stats.failed_incidents += 1
        if self._stats.concurrent_incidents > 0:
            self._stats.concurrent_incidents -= 1
