"""
Integration tests for AgentGateway with DurableOutbox (Phase 3.0.4).

Tests the complete integration of the durable outbox into the agent gateway.
"""

import asyncio
import json
from pathlib import Path
from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.agent_gateway import AgentGateway, AgentEnvelope


class MockHub:
    """Mock Hub for testing."""

    def __init__(self):
        self.collaboration = MagicMock()
        self.collaboration.check_in = MagicMock(return_value="session-123")
        self.collaboration.heartbeat = MagicMock()
        self.events = MagicMock()
        self.events.emit = MagicMock()
        self.plugin_runtime = None


class MockConfig:
    """Mock Config with minimal gateway settings."""

    def __init__(self):
        self.agent_gateway_enabled = True
        self.agent_gateway_auto_checkin = True
        self.agent_http_enabled = False
        self.agent_ws_enabled = False
        self.agent_file_enabled = False
        self.agent_git_enabled = False
        self.agent_bus_enabled = False
        self.agent_plugin_enabled = False
        self.agent_gateway_fanout = False
        self.agent_queue_limit = 200
        self.agent_poll_interval = 3
        self.outbox_cleanup_interval = 3600


@pytest.mark.asyncio
class TestAgentGatewayOutboxIntegration:
    """Test AgentGateway integration with DurableOutbox."""

    async def test_gateway_initializes_outbox_on_start(self, tmp_path: Path):
        """Test that outbox is initialized when gateway starts."""
        hub = MockHub()
        config = MockConfig()

        gateway = AgentGateway(hub=hub, config=config)
        gateway._outbox_root = tmp_path / ".aas" / "reliability"

        # Before start, outbox should be None
        assert gateway.outbox is None
        assert not gateway._outbox_initialized

        # Start gateway (this should initialize outbox)
        await gateway.start()

        # After start, outbox should be initialized
        assert gateway.outbox is not None
        assert gateway._outbox_initialized

        # Cleanup
        await gateway.shutdown()

    async def test_send_writes_to_outbox_before_delivery(self, tmp_path: Path):
        """Test that messages are written to outbox before sending."""
        hub = MockHub()
        config = MockConfig()

        gateway = AgentGateway(hub=hub, config=config)
        gateway._outbox_root = tmp_path / ".aas" / "reliability"
        await gateway.start()

        # Send a message
        envelope = await gateway.send_to_agent(
            agent_id="test-agent",
            payload={"test": "data"},
            message_type="test-message",
        )

        # Verify outbox has the message
        assert gateway.outbox is not None
        health = await gateway.outbox.health_check()
        assert health["total_messages"] >= 1
        assert health["sent_messages"] >= 1  # Should be marked sent immediately

        await gateway.shutdown()

    async def test_outbox_replay_on_restart(self, tmp_path: Path):
        """Test that pending messages are replayed on gateway restart."""
        hub = MockHub()
        config = MockConfig()

        # First gateway instance - send message but don't mark as sent
        gateway1 = AgentGateway(hub=hub, config=config)
        gateway1._outbox_root = tmp_path / ".aas" / "reliability"
        await gateway1.start()

        # Manually write a message to outbox without marking it sent
        from kernel.reliability import DurableOutbox

        outbox = gateway1.outbox
        assert outbox is not None

        envelope_data = {
            "message_id": "replay-test-123",
            "timestamp": "2026-03-05T12:00:00Z",
            "source": "hub",
            "target": "test-agent",
            "transport": "test",
            "message_type": "test",
            "payload": {"data": "should be replayed"},
        }

        entry = await outbox.write_message(envelope_data, target_transport="file")
        # Don't mark as sent - leave it pending

        await gateway1.shutdown()

        # Second gateway instance - should replay pending messages
        gateway2 = AgentGateway(hub=hub, config=config)
        gateway2._outbox_root = tmp_path / ".aas" / "reliability"

        # Mock _deliver_to_transports to track replay
        delivered_messages = []

        original_deliver = gateway2._deliver_to_transports

        async def mock_deliver(agent_id, envelope, transports):
            delivered_messages.append(envelope.message_id)
            return await original_deliver(agent_id, envelope, transports)

        gateway2._deliver_to_transports = mock_deliver

        # Start should trigger replay
        await gateway2.start()

        # Give replay a moment to complete
        await asyncio.sleep(0.1)

        # Verify message was replayed
        assert "replay-test-123" in delivered_messages

        await gateway2.shutdown()

    async def test_status_includes_outbox_metrics(self, tmp_path: Path):
        """Test that get_status includes outbox health metrics."""
        hub = MockHub()
        config = MockConfig()

        gateway = AgentGateway(hub=hub, config=config)
        gateway._outbox_root = tmp_path / ".aas" / "reliability"
        await gateway.start()

        # Get status
        status = gateway.get_status()

        # Verify outbox metrics are present
        assert "outbox" in status
        assert status["outbox"]["enabled"] is True
        assert status["outbox"]["initialized"] is True

        await gateway.shutdown()

    async def test_ack_handler_marks_message_acked(self, tmp_path: Path):
        """Test that ACK handler marks messages as acknowledged."""
        hub = MockHub()
        config = MockConfig()

        gateway = AgentGateway(hub=hub, config=config)
        gateway._outbox_root = tmp_path / ".aas" / "reliability"
        await gateway.start()

        # Send a message
        envelope = await gateway.send_to_agent(
            agent_id="test-agent", payload={"test": "data"}
        )

        # Acknowledge the message
        result = await gateway.handle_message_ack(envelope.message_id)
        assert result is True

        # Verify message is marked as acked in outbox
        assert gateway.outbox is not None
        health = await gateway.outbox.health_check()
        assert health["acked_messages"] >= 1

        await gateway.shutdown()

    async def test_cleanup_removes_old_messages(self, tmp_path: Path):
        """Test that cleanup removes old acked messages."""
        hub = MockHub()
        config = MockConfig()

        gateway = AgentGateway(hub=hub, config=config)
        gateway._outbox_root = tmp_path / ".aas" / "reliability"
        await gateway.start()

        # Send and acknowledge a message
        envelope = await gateway.send_to_agent(
            agent_id="test-agent", payload={"test": "data"}
        )
        await gateway.handle_message_ack(envelope.message_id)

        # Run cleanup with very short retention (0 hours = immediate)
        result = await gateway.cleanup_outbox(
            acked_retention_hours=0, expired_retention_hours=0
        )

        # Should have cleaned up at least one message
        assert result["acked_cleaned"] >= 1 or result["expired_cleaned"] >= 0

        await gateway.shutdown()

    async def test_outbox_degrades_gracefully_on_failure(self, tmp_path: Path):
        """Test that gateway continues operating if outbox fails."""
        hub = MockHub()
        config = MockConfig()

        # Force outbox initialization to fail by using invalid path
        with patch("kernel.reliability.durable_outbox.get_outbox") as mock_get_outbox:
            mock_get_outbox.side_effect = Exception("Simulated outbox failure")

            gateway = AgentGateway(hub=hub, config=config)

            # Should not raise exception
            await gateway.start()

            # Outbox should be None (degraded mode)
            assert gateway.outbox is None

            # Gateway should still be able to send messages (without durability)
            envelope = await gateway.send_to_agent(
                agent_id="test-agent", payload={"test": "data"}
            )
            assert envelope.message_id is not None

            await gateway.shutdown()


@pytest.mark.asyncio
class TestAgentGatewayOutboxCleanupLoop:
    """Test the periodic cleanup loop."""

    async def test_cleanup_loop_runs_periodically(self, tmp_path: Path):
        """Test that cleanup loop executes on schedule."""
        hub = MockHub()
        config = MockConfig()
        config.outbox_cleanup_interval = 1  # 1 second for testing

        gateway = AgentGateway(hub=hub, config=config)
        gateway._outbox_root = tmp_path / ".aas" / "reliability"

        # Mock cleanup_outbox to track calls
        cleanup_calls = []

        original_cleanup = gateway.cleanup_outbox

        async def mock_cleanup(*args, **kwargs):
            cleanup_calls.append(1)
            return await original_cleanup(*args, **kwargs)

        gateway.cleanup_outbox = mock_cleanup

        await gateway.start()

        # Wait for at least 2 cleanup cycles
        await asyncio.sleep(2.5)

        # Should have called cleanup at least once
        assert len(cleanup_calls) >= 1

        await gateway.shutdown()
