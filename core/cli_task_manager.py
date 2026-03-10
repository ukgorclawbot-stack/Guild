"""CLI Task Management - Command-line interface for task operations."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum
from datetime import datetime, timezone

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class TaskStatus(Enum):
    """Task execution status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"


@dataclass
class CLITask:
    """Task for CLI execution."""

    task_id: str
    name: str
    description: str = ""
    status: TaskStatus = TaskStatus.PENDING
    priority: int = 5  # 1-10, lower is higher priority
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "task_id": self.task_id,
            "name": self.name,
            "description": self.description,
            "status": self.status.value,
            "priority": self.priority,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "tags": self.tags,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "CLITask":
        """Create from dictionary."""
        return cls(
            task_id=data["task_id"],
            name=data["name"],
            description=data.get("description", ""),
            status=TaskStatus(data.get("status", "pending")),
            priority=data.get("priority", 5),
            created_at=_ensure_utc(
                datetime.fromisoformat(data["created_at"])
                if data.get("created_at")
                else _utc_now()
            ),
            updated_at=_ensure_utc(
                datetime.fromisoformat(data["updated_at"])
                if data.get("updated_at")
                else _utc_now()
            ),
            tags=data.get("tags", []),
            metadata=data.get("metadata", {}),
        )


@dataclass
class TaskFilter:
    """Filter criteria for task queries."""

    status: Optional[TaskStatus] = None
    priority: Optional[int] = None
    tags: List[str] = field(default_factory=list)
    search_text: str = ""


class CLITaskManager(LifecycleStateMixin):
    """Manage tasks from CLI."""

    def __init__(self):
        """Initialize task manager."""
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.tasks: Dict[str, CLITask] = {}
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        """Return current status payload."""
        task_count = len(self.tasks)
        counts = self.get_task_count_by_status()
        pending = counts.get(TaskStatus.PENDING, 0)
        running = counts.get(TaskStatus.RUNNING, 0)
        failed = counts.get(TaskStatus.FAILED, 0)
        health_status = HealthStatus.DEGRADED if failed > 0 else HealthStatus.HEALTHY
        payload = (
            StatusPayloadBuilder(service_name="CLITaskManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("task_count", task_count)
            .with_metric("pending_tasks", pending)
            .with_metric("running_tasks", running)
            .with_metric("failed_tasks", failed)
            .build()
        )
        payload["type"] = "CLITaskManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        """Perform health check."""
        task_count = len(self.tasks)
        counts = self.get_task_count_by_status()
        failed = counts.get(TaskStatus.FAILED, 0)
        checks = {
            "task_registry_accessible": True,
            "no_failed_tasks": failed == 0,
        }
        is_healthy = checks["task_registry_accessible"]
        status = HealthStatus.HEALTHY if failed == 0 else HealthStatus.DEGRADED
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"CLITaskManager has {task_count} task(s), {failed} failed",
            checks=checks,
        )

    def create_task(
        self,
        task_id: str,
        name: str,
        description: str = "",
        priority: int = 5,
        tags: Optional[List[str]] = None,
    ) -> CLITask:
        """Create new task."""
        if task_id in self.tasks:
            raise ValueError(f"Task {task_id} already exists")

        task = CLITask(
            task_id=task_id,
            name=name,
            description=description,
            priority=priority,
            tags=tags or [],
        )
        self.tasks[task_id] = task
        return task

    def get_task(self, task_id: str) -> Optional[CLITask]:
        """Get task by ID."""
        return self.tasks.get(task_id)

    def update_task_status(self, task_id: str, status: TaskStatus) -> bool:
        """Update task status."""
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        task.status = status
        task.updated_at = _utc_now()
        return True

    def list_tasks(self, filter_criteria: Optional[TaskFilter] = None) -> List[CLITask]:
        """List tasks with optional filtering."""
        tasks = list(self.tasks.values())

        if filter_criteria is None:
            return sorted(tasks, key=lambda t: (t.priority, t.created_at))

        if filter_criteria.status:
            tasks = [t for t in tasks if t.status == filter_criteria.status]

        if filter_criteria.priority is not None:
            tasks = [t for t in tasks if t.priority == filter_criteria.priority]

        if filter_criteria.tags:
            tasks = [
                t for t in tasks if any(tag in t.tags for tag in filter_criteria.tags)
            ]

        if filter_criteria.search_text:
            search = filter_criteria.search_text.lower()
            tasks = [
                t
                for t in tasks
                if search in t.name.lower() or search in t.description.lower()
            ]

        return sorted(tasks, key=lambda t: (t.priority, t.created_at))

    def delete_task(self, task_id: str) -> bool:
        """Delete task."""
        if task_id in self.tasks:
            del self.tasks[task_id]
            return True
        return False

    def get_task_count(self) -> int:
        """Get total number of tasks."""
        return len(self.tasks)

    def get_task_count_by_status(self) -> Dict[TaskStatus, int]:
        """Get task count by status."""
        counts = {status: 0 for status in TaskStatus}
        for task in self.tasks.values():
            counts[task.status] += 1
        return counts

    def export_tasks(self) -> List[Dict]:
        """Export all tasks as list of dicts."""
        return [task.to_dict() for task in self.tasks.values()]

    def import_tasks(self, task_list: List[Dict]) -> int:
        """Import tasks from list of dicts."""
        count = 0
        for task_data in task_list:
            task_id = task_data.get("task_id")
            if task_id and task_id not in self.tasks:
                task = CLITask.from_dict(task_data)
                self.tasks[task_id] = task
                count += 1
        return count

    def tag_task(self, task_id: str, tag: str) -> bool:
        """Add tag to task."""
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        if tag not in task.tags:
            task.tags.append(tag)
            task.updated_at = _utc_now()
        return True

    def remove_tag(self, task_id: str, tag: str) -> bool:
        """Remove tag from task."""
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        if tag in task.tags:
            task.tags.remove(tag)
            task.updated_at = _utc_now()
            return True
        return False

    def set_metadata(self, task_id: str, key: str, value: str) -> bool:
        """Set task metadata."""
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        task.metadata[key] = value
        task.updated_at = _utc_now()
        return True
