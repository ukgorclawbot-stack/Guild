"""IPC Command Queueing - Message queue for IPC command flow."""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List, Callable
from enum import Enum
from datetime import datetime, UTC
import asyncio
from collections import deque


def _utc_now() -> datetime:
    return datetime.now(UTC)


class CommandPriority(Enum):
    """Priority levels for IPC commands."""

    CRITICAL = 0
    HIGH = 1
    NORMAL = 2
    LOW = 3


@dataclass
class QueuedCommand:
    """Command in the message queue."""

    command_id: str
    command_data: Dict[str, Any]
    priority: CommandPriority = CommandPriority.NORMAL
    created_at: datetime = field(default_factory=_utc_now)
    retries: int = 0
    max_retries: int = 3
    timeout_seconds: int = 30
    metadata: Dict[str, Any] = field(default_factory=dict)

    def is_expired(self) -> bool:
        """Check if command has exceeded timeout."""
        elapsed = (_utc_now() - self.created_at).total_seconds()
        return elapsed > self.timeout_seconds

    def can_retry(self) -> bool:
        """Check if command can be retried."""
        return self.retries < self.max_retries and not self.is_expired()


@dataclass
class QueueStatistics:
    """Statistics about command queue."""

    total_queued: int = 0
    total_processed: int = 0
    total_failed: int = 0
    total_retried: int = 0
    current_queue_size: int = 0
    avg_processing_time_ms: float = 0.0
    oldest_command_age_seconds: float = 0.0


class CommandQueue:
    """Priority-based command queue for IPC."""

    def __init__(self, max_queue_size: int = 10000):
        """Initialize command queue."""
        self.max_queue_size = max_queue_size
        self.queues: Dict[CommandPriority, deque] = {
            priority: deque(maxlen=max_queue_size) for priority in CommandPriority
        }
        self.stats = QueueStatistics()
        self.processing_times: List[float] = []

    def enqueue(self, command: QueuedCommand) -> bool:
        """Add command to queue."""
        if len(self) >= self.max_queue_size:
            return False

        self.queues[command.priority].append(command)
        self.stats.total_queued += 1
        self.stats.current_queue_size = len(self)
        return True

    def dequeue(self) -> Optional[QueuedCommand]:
        """Remove and return highest priority command."""
        # Check priority queues in order
        for priority in sorted(CommandPriority, key=lambda p: p.value):
            queue = self.queues[priority]
            while queue:
                cmd = queue.popleft()
                if not cmd.is_expired():
                    self.stats.current_queue_size = len(self)
                    return cmd
                else:
                    self.stats.total_failed += 1

        return None

    def requeue(self, command: QueuedCommand) -> bool:
        """Re-queue a command for retry."""
        if command.can_retry():
            command.retries += 1
            self.stats.total_retried += 1
            return self.enqueue(command)
        else:
            self.stats.total_failed += 1
            return False

    def record_processing_time(self, time_ms: float):
        """Record command processing time for statistics."""
        self.processing_times.append(time_ms)
        if len(self.processing_times) > 1000:
            self.processing_times.pop(0)

        if self.processing_times:
            self.stats.avg_processing_time_ms = sum(self.processing_times) / len(
                self.processing_times
            )

    def get_oldest_command_age(self) -> float:
        """Get age of oldest command in queue."""
        for priority in sorted(CommandPriority, key=lambda p: p.value):
            queue = self.queues[priority]
            if queue:
                oldest = queue[0]
                age = (_utc_now() - oldest.created_at).total_seconds()
                self.stats.oldest_command_age_seconds = age
                return age

        return 0.0

    def get_statistics(self) -> QueueStatistics:
        """Get current queue statistics."""
        self.stats.current_queue_size = len(self)
        self.get_oldest_command_age()
        return self.stats

    def __len__(self) -> int:
        """Get total queue length."""
        return sum(len(q) for q in self.queues.values())

    def clear(self):
        """Clear all queues."""
        for queue in self.queues.values():
            queue.clear()
        self.stats.current_queue_size = 0


class AsyncCommandProcessor:
    """Process commands from queue asynchronously."""

    def __init__(self, queue: CommandQueue, num_workers: int = 4):
        """Initialize async processor."""
        self.queue = queue
        self.num_workers = num_workers
        self.is_running = False
        self.workers: List[asyncio.Task] = []
        self.handlers: Dict[str, Callable] = {}

    def register_handler(self, command_type: str, handler: Callable):
        """Register handler for command type."""
        self.handlers[command_type] = handler

    async def start(self):
        """Start processing commands."""
        self.is_running = True
        self.workers = [
            asyncio.create_task(self._worker()) for _ in range(self.num_workers)
        ]
        await asyncio.gather(*self.workers)

    async def stop(self):
        """Stop processing commands."""
        self.is_running = False
        for worker in self.workers:
            worker.cancel()

    async def _worker(self):
        """Worker task to process commands."""
        while self.is_running:
            command = self.queue.dequeue()
            if command is None:
                await asyncio.sleep(0.1)
                continue

            try:
                start_time = _utc_now()

                # Get handler for command type
                cmd_type = command.command_data.get("type", "unknown")
                handler = self.handlers.get(cmd_type)

                if handler:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(command)
                    else:
                        handler(command)
                else:
                    raise ValueError(f"No handler for command type: {cmd_type}")

                # Record processing time
                elapsed_ms = (_utc_now() - start_time).total_seconds() * 1000
                self.queue.record_processing_time(elapsed_ms)
                self.queue.stats.total_processed += 1

            except Exception:
                # Retry on failure
                if not self.queue.requeue(command):
                    self.queue.stats.total_failed += 1

    async def process_one(self) -> bool:
        """Process single command and return success."""
        command = self.queue.dequeue()
        if command is None:
            return False

        try:
            cmd_type = command.command_data.get("type", "unknown")
            handler = self.handlers.get(cmd_type)

            if handler:
                if asyncio.iscoroutinefunction(handler):
                    await handler(command)
                else:
                    handler(command)

                self.queue.stats.total_processed += 1
                return True
            else:
                raise ValueError(f"No handler for command type: {cmd_type}")

        except Exception:
            if not self.queue.requeue(command):
                self.queue.stats.total_failed += 1
            return False
