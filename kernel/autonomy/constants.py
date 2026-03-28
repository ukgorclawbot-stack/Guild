# Phase 4 Autonomy Constants

from enum import Enum
from dataclasses import dataclass
from typing import Optional


class EngineState(Enum):
    """Engine lifecycle states"""

    IDLE = "idle"
    RUNNING = "running"
    STOPPED = "stopped"


class IncidentState(Enum):
    """Incident lifecycle states"""

    CREATED = "created"
    INVESTIGATING = "investigating"
    EXECUTING = "executing"
    RESOLVED = "resolved"
    FAILED = "failed"


class ActionState(Enum):
    """Action lifecycle states"""

    PENDING = "pending"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class EngineConfig:
    """Engine configuration"""

    max_concurrent_incidents: int = 10
    action_timeout_seconds: int = 60
    max_retries: int = 3
    memory_store: Optional[object] = None
    durable_outbox: Optional[object] = None

    def validate(self) -> None:
        """Validate configuration"""
        if self.max_concurrent_incidents < 1:
            raise ValueError("max_concurrent_incidents must be >= 1")
        if self.action_timeout_seconds < 1:
            raise ValueError("action_timeout_seconds must be >= 1")
        if self.max_retries < 0:
            raise ValueError("max_retries must be >= 0")


# Default configuration
DEFAULT_CONFIG = EngineConfig()
