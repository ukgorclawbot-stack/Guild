# Phase 4 Multi-Incident Coordination

from typing import Dict, Optional, List
from dataclasses import dataclass, field
from kernel.autonomy.models import Action
from kernel.autonomy.exceptions import CoordinationError


@dataclass
class QueuedAction:
    """Action queued for execution"""

    action: Action
    priority: int = 0

    def __lt__(self, other):
        """Compare for priority queue ordering"""
        # Higher priority goes first (opposite of normal sort)
        if self.priority != other.priority:
            return self.priority > other.priority
        # Within same priority, maintain FIFO via insertion order
        return False


class ExecutionQueue:
    """FIFO action execution queue with priority support"""

    def __init__(self, max_concurrent: int = 10):
        """Initialize execution queue

        Args:
            max_concurrent: Maximum concurrent executions
        """
        self.max_concurrent = max_concurrent
        self._queue: List[QueuedAction] = []
        self._executing: Dict[str, Action] = {}

    def enqueue_action(self, action: Action, priority: int = 0) -> None:
        """Enqueue action for execution

        Args:
            action: Action to queue
            priority: Priority level (higher = executed first)
        """
        self._queue.append(QueuedAction(action, priority))
        # Sort by priority
        self._queue.sort()

    def dequeue_action(self) -> Optional[Action]:
        """Dequeue next action if capacity available

        Returns:
            Action to execute, or None if queue empty or at capacity
        """
        if len(self._executing) >= self.max_concurrent or not self._queue:
            return None

        queued = self._queue.pop(0)
        action = queued.action
        self._executing[action.id] = action
        return action

    def mark_completed(self, action_id: str) -> None:
        """Mark action as completed

        Args:
            action_id: ID of completed action
        """
        if action_id in self._executing:
            del self._executing[action_id]

    def get_queue_size(self) -> int:
        """Get pending queue size"""
        return len(self._queue)

    def get_executing_count(self) -> int:
        """Get currently executing count"""
        return len(self._executing)

    def get_queue_stats(self) -> Dict:
        """Get queue statistics"""
        return {
            "pending": self.get_queue_size(),
            "executing": self.get_executing_count(),
            "max_concurrent": self.max_concurrent,
        }


class IncidentCoordinator:
    """Coordinates multi-incident execution"""

    def __init__(self, max_concurrent: int = 10):
        """Initialize coordinator

        Args:
            max_concurrent: Max concurrent incidents
        """
        self.max_concurrent = max_concurrent
        self._incidents: Dict[str, object] = {}  # type: ignore
        self._execution_queue = ExecutionQueue(max_concurrent)
        self._leader_id: Optional[str] = None
        self._paused = False

    def register_incident(self, incident_id: str, incident: object) -> None:
        """Register incident with coordinator

        Args:
            incident_id: Incident ID
            incident: Incident object
        """
        self._incidents[incident_id] = incident

    def unregister_incident(self, incident_id: str) -> None:
        """Unregister incident from coordinator

        Args:
            incident_id: Incident ID
        """
        if incident_id in self._incidents:
            del self._incidents[incident_id]

    def enqueue_action(self, action: Action, priority: int = 0) -> None:
        """Enqueue action for execution

        Args:
            action: Action to enqueue
            priority: Priority level (default 0)
        """
        self._execution_queue.enqueue_action(action, priority)

    def process_pending_actions(self) -> int:
        """Process pending actions up to capacity

        Returns:
            Count of actions processed
        """
        if self._paused:
            return 0

        processed = 0
        while True:
            action = self._execution_queue.dequeue_action()
            if not action:
                break
            processed += 1

        return processed

    def pause_execution(self) -> None:
        """Pause execution of pending actions"""
        self._paused = True

    def resume_execution(self) -> None:
        """Resume execution of pending actions"""
        self._paused = False

    def set_leader(self, incident_id: str) -> None:
        """Set leader incident

        Args:
            incident_id: Incident to make leader

        Raises:
            CoordinationError: If incident not found
        """
        if incident_id not in self._incidents:
            raise CoordinationError(f"Incident {incident_id} not found")
        self._leader_id = incident_id

    def get_leader(self) -> Optional[str]:
        """Get leader incident ID"""
        return self._leader_id

    def get_stats(self) -> Dict:
        """Get coordinator statistics"""
        return {
            "total_incidents": len(self._incidents),
            "leader_id": self._leader_id,
            "paused": self._paused,
            "queue": self._execution_queue.get_queue_stats(),
        }
