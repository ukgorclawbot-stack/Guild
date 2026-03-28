# Phase 4 Autonomy Models

from dataclasses import dataclass, field
from typing import Any, Dict, Optional
from datetime import datetime
import uuid

from kernel.autonomy.constants import IncidentState, ActionState


@dataclass
class Incident:
    """Incident container"""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = ""
    state: IncidentState = IncidentState.CREATED
    context: Dict[str, Any] = field(default_factory=dict)
    resolution: Optional[Dict[str, Any]] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    error: Optional[str] = None

    def investigate(self) -> None:
        """Transition to investigating"""
        if self.state != IncidentState.CREATED:
            raise ValueError(f"Cannot investigate from {self.state}")
        self.state = IncidentState.INVESTIGATING
        self.updated_at = datetime.now()

    def execute(self) -> None:
        """Transition to executing"""
        if self.state != IncidentState.INVESTIGATING:
            raise ValueError(f"Cannot execute from {self.state}")
        self.state = IncidentState.EXECUTING
        self.updated_at = datetime.now()

    def resolve(self, resolution: Dict[str, Any]) -> None:
        """Transition to resolved"""
        if self.state != IncidentState.EXECUTING:
            raise ValueError(f"Cannot resolve from {self.state}")
        self.state = IncidentState.RESOLVED
        self.resolution = resolution
        self.updated_at = datetime.now()

    def fail(self, error: str) -> None:
        """Transition to failed"""
        if self.state not in (IncidentState.EXECUTING, IncidentState.INVESTIGATING):
            raise ValueError(f"Cannot fail from {self.state}")
        self.state = IncidentState.FAILED
        self.error = error
        self.updated_at = datetime.now()

    def retry(self) -> None:
        """Transition back to investigating"""
        if self.state != IncidentState.FAILED:
            raise ValueError(f"Cannot retry from {self.state}")
        self.state = IncidentState.INVESTIGATING
        self.error = None
        self.updated_at = datetime.now()

    def get_duration_seconds(self) -> float:
        """Get duration in seconds"""
        return (self.updated_at - self.created_at).total_seconds()


@dataclass
class Action:
    """Action container"""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    incident_id: str = ""
    type: str = ""
    params: Dict[str, Any] = field(default_factory=dict)
    state: ActionState = ActionState.PENDING
    executor_fn: Optional[callable] = None
    result: Optional[Any] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    retry_count: int = 0

    def start(self) -> None:
        """Transition to executing"""
        if self.state != ActionState.PENDING:
            raise ValueError(f"Cannot start from {self.state}")
        self.state = ActionState.EXECUTING
        self.started_at = datetime.now()

    def complete(self, result: Any) -> None:
        """Transition to completed"""
        if self.state != ActionState.EXECUTING:
            raise ValueError(f"Cannot complete from {self.state}")
        self.state = ActionState.COMPLETED
        self.result = result
        self.completed_at = datetime.now()

    def fail(self, error: str) -> None:
        """Transition to failed"""
        if self.state != ActionState.EXECUTING:
            raise ValueError(f"Cannot fail from {self.state}")
        self.state = ActionState.FAILED
        self.error = error
        self.completed_at = datetime.now()

    def retry(self) -> None:
        """Transition back to pending"""
        if self.state != ActionState.FAILED:
            raise ValueError(f"Cannot retry from {self.state}")
        self.state = ActionState.PENDING
        self.error = None
        self.retry_count += 1

    def get_duration_seconds(self) -> float:
        """Get duration in seconds"""
        if not self.started_at:
            return 0.0
        end = self.completed_at or datetime.now()
        return (end - self.started_at).total_seconds()
