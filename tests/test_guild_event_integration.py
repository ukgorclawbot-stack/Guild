"""Integration tests for Guild work packet event emission."""

import importlib
import os
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Dict, Any, List

import pytest
from fastapi.testclient import TestClient

from uaf.work_packet_event_emitter import WorkPacketEventEmitter, WorkPacketEvent


@pytest.fixture
def captured_events():
    """Fixture that captures events emitted during tests."""
    captured: List[WorkPacketEvent] = []
    
    def capture_callback(event: WorkPacketEvent):
        captured.append(event)
    
    emitter = WorkPacketEventEmitter.get_instance()
    
    # Store original callbacks and events
    original_callbacks = emitter.event_callbacks.copy()
    original_events = emitter.events.copy()
    
    # Clear and setup
    emitter.event_callbacks.clear()
    emitter.events.clear()
    emitter.register_callback(capture_callback)
    
    yield captured
    
    # Restore original state
    emitter.event_callbacks = original_callbacks
    emitter.events = original_events


def test_work_packet_create_emits_event(captured_events):
    """Test that creating a work packet emits WORK_PACKET_CREATED event."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        
        # Save and clear environment
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_packets = os.environ.get("AAS_LOCAL_AGENT_WORK_PACKETS_DIR")
        
        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(root / "units")
        os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = str(root / "packets")
        
        try:
            import plugins.local_agent_host.server as server
            
            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)
            
            # Create work packet
            packet_id = f"test-packet-{uuid.uuid4().hex[:8]}"
            response = client.post(
                "/work/packet/create",
                json={
                    "packetId": packet_id,
                    "title": "Test Event Emission",
                    "goal": "Verify events are emitted",
                    "constraints": ["test-only"],
                    "verifyCommands": ["echo test"],
                },
            )
            
            assert response.status_code == 200
            
            # Verify event was emitted
            assert len(captured_events) == 1, f"Expected 1 event, got {len(captured_events)}"
            event = captured_events[0]
            
            assert event.event_type.value == "work_packet_created"
            assert event.work_packet_id == packet_id
            assert event.source_system.value == "execution_engine"
            assert event.metadata.get("title") == "Test Event Emission"
            assert event.metadata.get("state") == "open"
            
        finally:
            # Restore environment
            if prev_token:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_units:
                os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = prev_units
            if prev_packets:
                os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = prev_packets


def test_work_packet_state_change_emits_events(captured_events):
    """Test that advancing work packet state emits appropriate events."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_packets = os.environ.get("AAS_LOCAL_AGENT_WORK_PACKETS_DIR")
        
        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(root / "units")
        os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = str(root / "packets")
        
        try:
            import plugins.local_agent_host.server as server
            
            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)
            
            # Create work packet
            packet_id = f"test-packet-{uuid.uuid4().hex[:8]}"
            create_response = client.post(
                "/work/packet/create",
                json={
                    "packetId": packet_id,
                    "title": "Test State Changes",
                    "goal": "Verify state change events",
                },
            )
            assert create_response.status_code == 200
            
            # Clear create event
            captured_events.clear()
            
            # Advance to in_progress
            response = client.post(
                "/work/packet/advance",
                json={
                    "packetId": packet_id,
                    "phase": "do",
                    "state": "in_progress",
                    "text": "Starting work",
                },
            )
            assert response.status_code == 200
            
            assert len(captured_events) == 1
            event = captured_events[0]
            assert event.event_type.value == "work_packet_executing"
            assert event.work_packet_id == packet_id
            assert event.metadata.get("old_state") == "open"
            assert event.metadata.get("new_state") == "in_progress"
            
            # Clear events
            captured_events.clear()
            
            # Advance to done
            response = client.post(
                "/work/packet/advance",
                json={
                    "packetId": packet_id,
                    "phase": "verify",
                    "state": "done",
                    "text": "Completed successfully",
                },
            )
            assert response.status_code == 200
            
            assert len(captured_events) == 1
            event = captured_events[0]
            assert event.event_type.value == "work_packet_completed"
            assert event.work_packet_id == packet_id
            assert event.metadata.get("old_state") == "in_progress"
            assert event.metadata.get("new_state") == "done"
            
        finally:
            if prev_token:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_units:
                os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = prev_units
            if prev_packets:
                os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = prev_packets


def test_runtime_delegation_emits_started_event(captured_events):
    """Test that delegating to runtime emits WORK_PACKET_STARTED event."""
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_packets = os.environ.get("AAS_LOCAL_AGENT_WORK_PACKETS_DIR")
        
        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(root / "units")
        os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = str(root / "packets")
        
        try:
            import plugins.local_agent_host.server as server
            
            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)
            
            # Create work packet
            packet_id = f"test-packet-{uuid.uuid4().hex[:8]}"
            create_response = client.post(
                "/work/packet/create",
                json={
                    "packetId": packet_id,
                    "title": "Test Runtime Delegation",
                },
            )
            assert create_response.status_code == 200
            
            # Clear create event
            captured_events.clear()
            
            # Delegate to runtime (dry run to avoid actual execution)
            unit_id = f"test-unit-{uuid.uuid4().hex[:8]}"
            response = client.post(
                "/work/packet/delegate/runtime",
                json={
                    "packetId": packet_id,
                    "spec": {
                        "unitId": unit_id,
                        "command": "echo",
                        "args": ["test"],
                        "killTree": True,
                        "jobObject": True,
                    },
                    "timeoutSec": 30,
                    "captureLogs": True,
                    "dryRun": True,  # Don't actually execute
                },
            )
            
            # Dry run should not emit events (only actual execution)
            assert len(captured_events) == 0
            
            # Now test with actual execution (but use a fast command)
            captured_events.clear()
            unit_id2 = f"test-unit-{uuid.uuid4().hex[:8]}"
            
            # Note: This will actually run the command
            if sys.platform == "win32":
                command = "cmd.exe"
                args = ["/c", "echo", "test"]
            else:
                command = "echo"
                args = ["test"]
            
            response = client.post(
                "/work/packet/delegate/runtime",
                json={
                    "packetId": packet_id,
                    "spec": {
                        "unitId": unit_id2,
                        "command": command,
                        "args": args,
                        "killTree": True,
                        "jobObject": False,  # Disable job object for simple command
                    },
                    "timeoutSec": 5,
                    "captureLogs": True,
                    "dryRun": False,
                },
            )
            
            assert response.status_code == 200
            
            # Should have emitted WORK_PACKET_STARTED
            assert len(captured_events) >= 1, f"Expected at least 1 event, got {len(captured_events)}"
            
            started_events = [e for e in captured_events if e.event_type.value == "work_packet_started"]
            assert len(started_events) == 1
            
            event = started_events[0]
            assert event.work_packet_id == packet_id
            assert event.source_system.value == "execution_engine"
            assert event.metadata.get("unit_id") == unit_id2

            # Ensure process is not holding log files before temp-dir cleanup.
            for _ in range(30):
                status_response = client.get(f"/runtime/unit/status/{unit_id2}")
                if status_response.status_code != 200:
                    break
                state = str(status_response.json().get("state") or "").strip().lower()
                if state != "running":
                    break
                time.sleep(0.1)

            # Best-effort final stop to release handles on Windows.
            client.post("/runtime/unit/stop", json={"unitId": unit_id2})
            
        finally:
            if prev_token:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_units:
                os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = prev_units
            if prev_packets:
                os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = prev_packets


def test_event_persistence_callback():
    """Test that event callbacks can persist events to external store."""
    persisted_events: List[Dict[str, Any]] = []
    
    def persistence_callback(event: WorkPacketEvent):
        """Simulates writing to a database or file."""
        persisted_events.append({
            "event_id": event.event_id,
            "event_type": event.event_type.value,  # Get enum value
            "work_packet_id": event.work_packet_id,
            "timestamp": event.timestamp_utc,
            "source": event.source_system.value,  # Get enum value
            "metadata": event.metadata,
        })
    
    emitter = WorkPacketEventEmitter.get_instance()
    emitter.register_callback(persistence_callback)
    
    try:
        # Emit some test events
        emitter.emit(
            event_type="WORK_PACKET_CREATED",
            work_packet_id="test-wp-001",
            source="test_system",
            metadata={"test": True}
        )
        
        emitter.emit(
            event_type="WORK_PACKET_COMPLETED",
            work_packet_id="test-wp-001",
            source="test_system",
            metadata={"success": True}
        )
        
        # Verify callback was invoked
        assert len(persisted_events) == 2
        assert persisted_events[0]["event_type"] == "work_packet_created"
        assert persisted_events[1]["event_type"] == "work_packet_completed"
        assert persisted_events[0]["work_packet_id"] == "test-wp-001"
        
    finally:
        emitter.event_callbacks.clear()
        emitter.events.clear()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
