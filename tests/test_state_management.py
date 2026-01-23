"""Tests for State Management."""

import pytest
from datetime import datetime
from core.state_management import StateManager, StateChangeType, StateSnapshot
from pathlib import Path


def test_set_and_get_state():
    """Test setting and getting state."""
    sm = StateManager()
    sm.set_state("user", {"name": "Alice", "age": 30})
    assert sm.get_state("user") == {"name": "Alice", "age": 30}


def test_get_nonexistent_state():
    """Test getting nonexistent state returns default."""
    sm = StateManager()
    assert sm.get_state("missing", "default") == "default"


def test_update_state():
    """Test updating nested state."""
    sm = StateManager()
    sm.set_state("config", {"debug": False})
    sm.update_state("config", {"debug": True, "level": 5})
    assert sm.get_state("config") == {"debug": True, "level": 5}


def test_delete_state():
    """Test deleting state."""
    sm = StateManager()
    sm.set_state("temp", {"data": 123})
    assert sm.delete_state("temp")
    assert sm.get_state("temp") is None


def test_delete_nonexistent():
    """Test deleting nonexistent state."""
    sm = StateManager()
    assert not sm.delete_state("missing")


def test_clear_state():
    """Test clearing all state."""
    sm = StateManager()
    sm.set_state("a", 1)
    sm.set_state("b", 2)
    sm.clear_state()
    assert sm.get_all_state() == {}


def test_get_all_state():
    """Test getting all state."""
    sm = StateManager()
    sm.set_state("user", "Alice")
    sm.set_state("count", 42)
    state = sm.get_all_state()
    assert state == {"user": "Alice", "count": 42}


def test_versioning():
    """Test state versioning."""
    sm = StateManager()
    sm.set_state("x", 1)
    assert sm.get_version() == 1
    sm.set_state("x", 2)
    assert sm.get_version() == 2


def test_snapshots():
    """Test state snapshots."""
    sm = StateManager()
    sm.set_state("data", 1)
    sm.set_state("data", 2)
    snapshot = sm.get_snapshot(2)
    assert snapshot is not None
    assert snapshot.version == 2
    assert snapshot.data == {"data": 2}


def test_restore_snapshot():
    """Test restoring from snapshot."""
    sm = StateManager()
    sm.set_state("value", 100)
    v1 = sm.get_version()
    sm.set_state("value", 200)
    assert sm.restore_snapshot(v1)
    assert sm.get_state("value") == 100


def test_snapshots_range():
    """Test getting snapshot range."""
    sm = StateManager()
    for i in range(5):
        sm.set_state("num", i)
    snapshots = sm.get_snapshots_range(2, 4)
    assert len(snapshots) >= 2


def test_subscribers():
    """Test state change subscribers."""
    sm = StateManager()
    changes = []

    def on_change(key, value, version):
        changes.append((key, value, version))

    sm.subscribe("count", on_change)
    sm.set_state("count", 10)
    assert len(changes) == 1
    assert changes[0] == ("count", 10, 1)


def test_unsubscribe():
    """Test unsubscribing from changes."""
    sm = StateManager()
    changes = []

    def on_change(key, value, version):
        changes.append((key, value))

    sm.subscribe("data", on_change)
    sm.set_state("data", 1)
    assert sm.unsubscribe("data", on_change)
    sm.set_state("data", 2)
    assert len(changes) == 1


def test_wildcard_subscriber():
    """Test wildcard subscriber."""
    sm = StateManager()
    changes = []

    def on_any_change(key, value, version):
        changes.append(key)

    sm.subscribe("*", on_any_change)
    sm.set_state("a", 1)
    sm.set_state("b", 2)
    assert len(changes) == 2


def test_transaction_commit():
    """Test transaction commit."""
    sm = StateManager()
    tx = sm.begin_transaction("tx1")
    tx.add_operation("set", "x", 100)
    tx.add_operation("set", "y", 200)
    assert sm.commit_transaction("tx1")
    assert sm.get_state("x") == 100
    assert sm.get_state("y") == 200


def test_transaction_rollback():
    """Test transaction rollback."""
    sm = StateManager()
    tx = sm.begin_transaction("tx1")
    tx.add_operation("set", "x", 100)
    assert sm.rollback_transaction("tx1")
    assert sm.get_state("x") is None


def test_max_snapshots_limit():
    """Test max snapshots limit."""
    sm = StateManager(max_snapshots=5)
    for i in range(10):
        sm.set_state("count", i)
    assert len(sm._snapshots) <= 5


def test_snapshot_metadata():
    """Test snapshot contains change metadata."""
    sm = StateManager()
    sm.set_state("key", "value")
    snapshot = sm.get_snapshot(1)
    assert snapshot.change_type == StateChangeType.SET
    assert snapshot.change_path == "key"
    assert isinstance(snapshot.timestamp, datetime)
