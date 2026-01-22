"""Tests for IPC queueing system."""

import pytest
import asyncio
from datetime import datetime, timedelta
from core.ipc_command_queue import (
    CommandQueue, QueuedCommand, CommandPriority, AsyncCommandProcessor,
    QueueStatistics
)


class TestQueuedCommand:
    """Test queued command model."""

    def test_command_creation(self):
        """Test basic command creation."""
        cmd = QueuedCommand(
            command_id="cmd_001",
            command_data={"type": "execute", "payload": "test"}
        )

        assert cmd.command_id == "cmd_001"
        assert cmd.retries == 0
        assert cmd.priority == CommandPriority.NORMAL

    def test_command_is_expired(self):
        """Test command expiration."""
        cmd = QueuedCommand(
            command_id="cmd_001",
            command_data={},
            timeout_seconds=1
        )

        # Fresh command not expired
        assert not cmd.is_expired()

        # Simulate old timestamp
        cmd.created_at = datetime.utcnow() - timedelta(seconds=2)
        assert cmd.is_expired()

    def test_command_can_retry(self):
        """Test retry capability."""
        cmd = QueuedCommand(
            command_id="cmd_001",
            command_data={},
            max_retries=3
        )

        # Can retry initially
        assert cmd.can_retry()

        # After max retries
        cmd.retries = 3
        assert not cmd.can_retry()

        # After expiry
        cmd.retries = 0
        cmd.created_at = datetime.utcnow() - timedelta(seconds=100)
        assert not cmd.can_retry()


class TestCommandQueue:
    """Test command queue."""

    @pytest.fixture
    def queue(self):
        """Create command queue."""
        return CommandQueue(max_queue_size=100)

    def test_enqueue_single(self, queue):
        """Test enqueueing single command."""
        cmd = QueuedCommand("cmd_001", {"type": "test"})
        success = queue.enqueue(cmd)

        assert success
        assert len(queue) == 1
        assert queue.stats.total_queued == 1

    def test_enqueue_multiple(self, queue):
        """Test enqueueing multiple commands."""
        for i in range(5):
            cmd = QueuedCommand(f"cmd_{i:03d}", {"type": "test"})
            assert queue.enqueue(cmd)

        assert len(queue) == 5

    def test_priority_ordering(self, queue):
        """Test priority-based dequeuing."""
        # Add low priority
        low_cmd = QueuedCommand(
            "low", {"type": "test"},
            priority=CommandPriority.LOW
        )
        queue.enqueue(low_cmd)

        # Add critical priority
        crit_cmd = QueuedCommand(
            "crit", {"type": "test"},
            priority=CommandPriority.CRITICAL
        )
        queue.enqueue(crit_cmd)

        # Critical should be dequeued first
        first = queue.dequeue()
        assert first.command_id == "crit"

        # Then low
        second = queue.dequeue()
        assert second.command_id == "low"

    def test_dequeue_expires_old_commands(self, queue):
        """Test that expired commands are skipped."""
        # Add expired command
        expired = QueuedCommand(
            "expired", {"type": "test"},
            timeout_seconds=1
        )
        expired.created_at = datetime.utcnow() - timedelta(seconds=2)
        queue.enqueue(expired)

        # Add fresh command
        fresh = QueuedCommand("fresh", {"type": "test"})
        queue.enqueue(fresh)

        # Dequeue should skip expired and return fresh
        cmd = queue.dequeue()
        assert cmd.command_id == "fresh"
        assert queue.stats.total_failed == 1

    def test_requeue(self, queue):
        """Test command requeue on failure."""
        cmd = QueuedCommand(
            "cmd_001", {"type": "test"},
            max_retries=2
        )
        queue.enqueue(cmd)
        queue.dequeue()

        # Requeue should succeed
        success = queue.requeue(cmd)
        assert success
        assert cmd.retries == 1
        assert queue.stats.total_retried == 1

        # Dequeue again
        cmd2 = queue.dequeue()
        assert cmd2.command_id == "cmd_001"

    def test_requeue_max_retries(self, queue):
        """Test requeue failure after max retries."""
        cmd = QueuedCommand(
            "cmd_001", {"type": "test"},
            max_retries=1
        )
        cmd.retries = 1

        # Should fail to requeue
        success = queue.requeue(cmd)
        assert not success
        assert queue.stats.total_failed == 1

    def test_queue_full(self, queue):
        """Test queue full behavior."""
        # Fill queue to max
        for i in range(100):
            cmd = QueuedCommand(f"cmd_{i:03d}", {"type": "test"})
            assert queue.enqueue(cmd)

        # Try to add one more
        cmd_extra = QueuedCommand("overflow", {"type": "test"})
        success = queue.enqueue(cmd_extra)
        assert not success

    def test_statistics(self, queue):
        """Test queue statistics."""
        for i in range(3):
            cmd = QueuedCommand(f"cmd_{i:03d}", {"type": "test"})
            queue.enqueue(cmd)

        stats = queue.get_statistics()

        assert stats.total_queued == 3
        assert stats.current_queue_size == 3
        assert stats.total_processed == 0

    def test_record_processing_time(self, queue):
        """Test processing time recording."""
        queue.record_processing_time(100.0)
        queue.record_processing_time(150.0)

        assert queue.stats.avg_processing_time_ms == 125.0

    def test_clear_queue(self, queue):
        """Test clearing queue."""
        for i in range(5):
            cmd = QueuedCommand(f"cmd_{i:03d}", {"type": "test"})
            queue.enqueue(cmd)

        queue.clear()

        assert len(queue) == 0
        assert queue.stats.current_queue_size == 0


class TestAsyncCommandProcessor:
    """Test async command processor."""

    @pytest.fixture
    def queue(self):
        """Create command queue."""
        return CommandQueue(max_queue_size=100)

    @pytest.fixture
    def processor(self, queue):
        """Create async processor."""
        return AsyncCommandProcessor(queue, num_workers=2)

    @pytest.mark.asyncio
    async def test_handler_registration(self, processor):
        """Test handler registration."""
        async def test_handler(cmd):
            pass

        processor.register_handler("test", test_handler)
        assert "test" in processor.handlers

    @pytest.mark.asyncio
    async def test_process_one_success(self, processor, queue):
        """Test processing single command successfully."""
        processed_commands = []

        async def handler(cmd):
            processed_commands.append(cmd.command_id)

        processor.register_handler("test", handler)
        cmd = QueuedCommand("cmd_001", {"type": "test"})
        queue.enqueue(cmd)

        success = await processor.process_one()

        assert success
        assert "cmd_001" in processed_commands
        assert queue.stats.total_processed == 1

    @pytest.mark.asyncio
    async def test_process_one_failure(self, processor, queue):
        """Test processing with handler failure."""
        async def failing_handler(cmd):
            raise ValueError("Test error")

        processor.register_handler("test", failing_handler)
        cmd = QueuedCommand(
            "cmd_001", {"type": "test"},
            max_retries=1
        )
        queue.enqueue(cmd)

        success = await processor.process_one()

        assert not success
        assert queue.stats.total_retried == 1

    @pytest.mark.asyncio
    async def test_process_one_no_handler(self, processor, queue):
        """Test processing with missing handler."""
        cmd = QueuedCommand("cmd_001", {"type": "unknown"})
        queue.enqueue(cmd)

        success = await processor.process_one()

        assert not success
        # Should retry on handler failure
        assert queue.stats.total_retried == 1
