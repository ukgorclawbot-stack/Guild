"""Agent lifecycle state machine for game automation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AgentLifecycleState(Enum):
    INIT = "init"
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class LifecycleTransition:
    from_state: AgentLifecycleState
    to_state: AgentLifecycleState
    reason: Optional[str]
    timestamp: datetime = field(default_factory=_utcnow)

    def to_dict(self) -> dict:
        return {
            "from_state": self.from_state.value,
            "to_state": self.to_state.value,
            "reason": self.reason,
            "timestamp": self.timestamp.isoformat(),
        }


class AgentLifecycle:
    """Simple lifecycle tracker with guarded transitions."""

    _allowed_transitions = {
        AgentLifecycleState.INIT: {
            AgentLifecycleState.READY,
            AgentLifecycleState.ERROR,
        },
        AgentLifecycleState.READY: {
            AgentLifecycleState.RUNNING,
            AgentLifecycleState.STOPPED,
            AgentLifecycleState.ERROR,
        },
        AgentLifecycleState.RUNNING: {
            AgentLifecycleState.PAUSED,
            AgentLifecycleState.READY,
            AgentLifecycleState.STOPPED,
            AgentLifecycleState.ERROR,
        },
        AgentLifecycleState.PAUSED: {
            AgentLifecycleState.RUNNING,
            AgentLifecycleState.READY,
            AgentLifecycleState.STOPPED,
            AgentLifecycleState.ERROR,
        },
        AgentLifecycleState.STOPPED: {
            AgentLifecycleState.READY,
            AgentLifecycleState.ERROR,
        },
        AgentLifecycleState.ERROR: {
            AgentLifecycleState.READY,
            AgentLifecycleState.STOPPED,
        },
    }

    def __init__(
        self,
        agent_id: str,
        initial_state: AgentLifecycleState = AgentLifecycleState.INIT,
    ) -> None:
        self.agent_id = agent_id
        self.state = initial_state
        self.history: List[LifecycleTransition] = []

    def can_transition(self, new_state: AgentLifecycleState) -> bool:
        return new_state in self._allowed_transitions.get(self.state, set())

    def transition(
        self, new_state: AgentLifecycleState, reason: Optional[str] = None
    ) -> None:
        if new_state == self.state:
            return
        if not self.can_transition(new_state):
            raise ValueError(
                f"Invalid transition from {self.state.value} to {new_state.value}"
            )
        transition = LifecycleTransition(
            from_state=self.state,
            to_state=new_state,
            reason=reason,
        )
        self.history.append(transition)
        self.state = new_state

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "state": self.state.value,
            "history": [item.to_dict() for item in self.history],
        }
