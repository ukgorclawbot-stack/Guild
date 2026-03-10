"""
State Management - Persist and retrieve application state with versioning.
"""

from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
from enum import Enum
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class StateChangeType(Enum):
    """Types of state changes."""

    SET = "set"
    UPDATE = "update"
    DELETE = "delete"
    CLEAR = "clear"


@dataclass
class StateSnapshot:
    """Immutable snapshot of application state."""

    version: int
    timestamp: datetime
    data: Dict[str, Any]
    change_type: StateChangeType
    change_path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert snapshot to dictionary."""
        return {
            "version": self.version,
            "timestamp": self.timestamp.isoformat(),
            "data": self.data,
            "change_type": self.change_type.value,
            "change_path": self.change_path,
        }


@dataclass
class StateTransaction:
    """Atomic transaction for state changes."""

    transaction_id: str
    operations: List[Dict[str, Any]] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
    status: str = "pending"

    def add_operation(self, op_type: str, key: str, value: Any) -> None:
        """Add operation to transaction."""
        self.operations.append({"type": op_type, "key": key, "value": value})

    def commit(self) -> None:
        """Mark transaction as committed."""
        self.status = "committed"

    def rollback(self) -> None:
        """Mark transaction as rolled back."""
        self.status = "rolled_back"


class StateManager(LifecycleStateMixin):
    """Manage application state with versioning and persistence."""

    def __init__(self, persist_path: Optional[Path] = None, max_snapshots: int = 100):
        """Initialize state manager."""
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.persist_path = persist_path
        self.max_snapshots = max_snapshots
        self._state: Dict[str, Any] = {}
        self._version = 0
        self._snapshots: List[StateSnapshot] = []
        self._listeners: Dict[str, List[Callable]] = {}
        self._transactions: Dict[str, StateTransaction] = {}
        if persist_path and persist_path.exists():
            self._load()
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        """Return state manager status payload."""
        persist_enabled = self.persist_path is not None
        snapshot_usage_ratio = (
            len(self._snapshots) / self.max_snapshots if self.max_snapshots > 0 else 0.0
        )
        health_status = (
            HealthStatus.DEGRADED if snapshot_usage_ratio > 0.95 else HealthStatus.HEALTHY
        )
        payload = (
            StatusPayloadBuilder(service_name="StateManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("state_keys", len(self._state))
            .with_metric("version", self._version)
            .with_metric("snapshots", len(self._snapshots))
            .with_metric("listeners", len(self._listeners))
            .with_metric("transactions", len(self._transactions))
            .with_metric("persistence_enabled", persist_enabled)
            .build()
        )
        payload["type"] = "StateManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        """Perform health checks for state manager."""
        checks = {
            "state_dict_accessible": isinstance(self._state, dict),
            "snapshots_accessible": isinstance(self._snapshots, list),
            "version_non_negative": self._version >= 0,
            "persistence_path_valid": self.persist_path is None
            or isinstance(self.persist_path, Path),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"StateManager healthy with {len(self._state)} state key(s)",
            checks=checks,
        )

    def set_state(self, key: str, value: Any) -> None:
        """Set state value."""
        self._state[key] = value
        self._version += 1
        snapshot = StateSnapshot(
            version=self._version,
            timestamp=datetime.now(),
            data=self._state.copy(),
            change_type=StateChangeType.SET,
            change_path=key,
        )
        self._snapshots.append(snapshot)
        if len(self._snapshots) > self.max_snapshots:
            self._snapshots.pop(0)
        self._notify_listeners(key, value)
        self._persist()

    def get_state(self, key: str, default: Any = None) -> Any:
        """Get state value."""
        return self._state.get(key, default)

    def update_state(self, key: str, updates: Dict[str, Any]) -> None:
        """Update nested state."""
        if key not in self._state:
            self._state[key] = {}
        if isinstance(self._state[key], dict):
            self._state[key].update(updates)
        self._version += 1
        snapshot = StateSnapshot(
            version=self._version,
            timestamp=datetime.now(),
            data=self._state.copy(),
            change_type=StateChangeType.UPDATE,
            change_path=key,
        )
        self._snapshots.append(snapshot)
        if len(self._snapshots) > self.max_snapshots:
            self._snapshots.pop(0)
        self._notify_listeners(key, self._state[key])
        self._persist()

    def delete_state(self, key: str) -> bool:
        """Delete state key."""
        if key in self._state:
            del self._state[key]
            self._version += 1
            snapshot = StateSnapshot(
                version=self._version,
                timestamp=datetime.now(),
                data=self._state.copy(),
                change_type=StateChangeType.DELETE,
                change_path=key,
            )
            self._snapshots.append(snapshot)
            if len(self._snapshots) > self.max_snapshots:
                self._snapshots.pop(0)
            self._notify_listeners(key, None)
            self._persist()
            return True
        return False

    def clear_state(self) -> None:
        """Clear all state."""
        self._state.clear()
        self._version += 1
        snapshot = StateSnapshot(
            version=self._version,
            timestamp=datetime.now(),
            data={},
            change_type=StateChangeType.CLEAR,
        )
        self._snapshots.append(snapshot)
        if len(self._snapshots) > self.max_snapshots:
            self._snapshots.pop(0)
        self._notify_listeners("*", None)
        self._persist()

    def get_all_state(self) -> Dict[str, Any]:
        """Get all state."""
        return self._state.copy()

    def get_version(self) -> int:
        """Get current state version."""
        return self._version

    def get_snapshot(self, version: int) -> Optional[StateSnapshot]:
        """Get state snapshot by version."""
        for snapshot in self._snapshots:
            if snapshot.version == version:
                return snapshot
        return None

    def get_snapshots_range(
        self, start_version: int, end_version: int
    ) -> List[StateSnapshot]:
        """Get snapshots in version range."""
        return [s for s in self._snapshots if start_version <= s.version <= end_version]

    def restore_snapshot(self, version: int) -> bool:
        """Restore state to snapshot version."""
        snapshot = self.get_snapshot(version)
        if snapshot:
            self._state = snapshot.data.copy()
            self._version = version
            self._persist()
            return True
        return False

    def subscribe(self, key: str, callback: Callable) -> None:
        """Subscribe to state changes."""
        if key not in self._listeners:
            self._listeners[key] = []
        self._listeners[key].append(callback)

    def unsubscribe(self, key: str, callback: Callable) -> bool:
        """Unsubscribe from state changes."""
        if key in self._listeners and callback in self._listeners[key]:
            self._listeners[key].remove(callback)
            return True
        return False

    def begin_transaction(self, transaction_id: str) -> StateTransaction:
        """Begin atomic transaction."""
        tx = StateTransaction(transaction_id=transaction_id)
        self._transactions[transaction_id] = tx
        return tx

    def commit_transaction(self, transaction_id: str) -> bool:
        """Commit transaction."""
        if transaction_id in self._transactions:
            tx = self._transactions[transaction_id]
            for op in tx.operations:
                if op["type"] == "set":
                    self.set_state(op["key"], op["value"])
                elif op["type"] == "delete":
                    self.delete_state(op["key"])
            tx.commit()
            return True
        return False

    def rollback_transaction(self, transaction_id: str) -> bool:
        """Rollback transaction."""
        if transaction_id in self._transactions:
            self._transactions[transaction_id].rollback()
            return True
        return False

    def _notify_listeners(self, key: str, value: Any) -> None:
        """Notify listeners of state changes."""
        if key in self._listeners:
            for callback in self._listeners[key]:
                callback(key, value, self._version)
        if "*" in self._listeners:
            for callback in self._listeners["*"]:
                callback(key, value, self._version)

    def _persist(self) -> None:
        """Persist state to disk."""
        if self.persist_path:
            self.persist_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "version": self._version,
                "state": self._state,
                "snapshots": [s.to_dict() for s in self._snapshots[-10:]],
            }
            with open(self.persist_path, "w") as f:
                json.dump(data, f, default=str, indent=2)

    def _load(self) -> None:
        """Load state from disk."""
        if self.persist_path and self.persist_path.exists():
            with open(self.persist_path, "r") as f:
                data = json.load(f)
                self._version = data.get("version", 0)
                self._state = data.get("state", {})
