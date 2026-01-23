"""
Async Command Handler - Handle commands asynchronously.
"""

from typing import Dict, List, Optional, Callable, Any, Awaitable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import asyncio
import uuid


class CommandStatus(Enum):
    """Status of command execution."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class CommandResult:
    """Result of command execution."""

    command_id: str
    status: CommandStatus
    output: Optional[Any] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    @property
    def duration(self) -> float:
        """Duration in seconds."""
        if not self.started_at or not self.completed_at:
            return 0.0
        return (self.completed_at - self.started_at).total_seconds()


@dataclass
class AsyncCommand:
    """Asynchronous command."""

    command_id: str
    name: str
    handler: Callable[..., Awaitable[Any]]
    args: List[Any] = field(default_factory=list)
    kwargs: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0  # Higher = more important
    created_at: datetime = field(default_factory=datetime.now)
    timeout: Optional[float] = None
    retries: int = 0
    max_retries: int = 3


class AsyncCommandHandler:
    """Handle asynchronous commands."""

    def __init__(self, max_concurrent: int = 10):
        """Initialize command handler."""
        self.max_concurrent = max_concurrent
        self._queue: List[AsyncCommand] = []
        self._running: Dict[str, asyncio.Task] = {}
        self._results: Dict[str, CommandResult] = {}
        self._handlers: Dict[str, Callable] = {}
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._completion_callbacks: Dict[str, List[Callable]] = {}

    def register_handler(
        self, name: str, handler: Callable[..., Awaitable[Any]]
    ) -> None:
        """Register command handler."""
        self._handlers[name] = handler

    def submit_command(
        self,
        name: str,
        args: Optional[List[Any]] = None,
        kwargs: Optional[Dict[str, Any]] = None,
        priority: int = 0,
        timeout: Optional[float] = None,
    ) -> str:
        """Submit command for execution."""
        if name not in self._handlers:
            raise ValueError(f"No handler registered for command: {name}")

        command_id = str(uuid.uuid4())
        command = AsyncCommand(
            command_id=command_id,
            name=name,
            handler=self._handlers[name],
            args=args or [],
            kwargs=kwargs or {},
            priority=priority,
            timeout=timeout,
        )

        self._queue.append(command)
        self._queue.sort(key=lambda c: (-c.priority, c.created_at))
        return command_id

    async def process_commands(self) -> None:
        """Process queued commands."""
        while self._queue:
            if len(self._running) >= self.max_concurrent:
                await asyncio.sleep(0.1)
                continue

            command = self._queue.pop(0)
            task = asyncio.create_task(self._execute_command(command))
            self._running[command.command_id] = task

        # Wait for remaining tasks
        if self._running:
            await asyncio.gather(*self._running.values(), return_exceptions=True)

    async def _execute_command(self, command: AsyncCommand) -> None:
        """Execute single command."""
        async with self._semaphore:
            result = CommandResult(
                command_id=command.command_id,
                status=CommandStatus.RUNNING,
                started_at=datetime.now(),
            )

            try:
                output = await asyncio.wait_for(
                    command.handler(*command.args, **command.kwargs),
                    timeout=command.timeout,
                )
                result.output = output
                result.status = CommandStatus.COMPLETED
            except asyncio.TimeoutError:
                result.error = "Command timeout"
                result.status = CommandStatus.FAILED
            except Exception as e:
                if command.retries < command.max_retries:
                    command.retries += 1
                    self._queue.append(command)
                    result.status = CommandStatus.FAILED
                    result.error = str(e)
                else:
                    result.error = str(e)
                    result.status = CommandStatus.FAILED

            result.completed_at = datetime.now()
            self._results[command.command_id] = result
            del self._running[command.command_id]
            self._notify_completion(command.command_id, result)

    def get_result(self, command_id: str) -> Optional[CommandResult]:
        """Get command result."""
        return self._results.get(command_id)

    def get_status(self, command_id: str) -> Optional[CommandStatus]:
        """Get command status."""
        if command_id in self._results:
            return self._results[command_id].status
        if command_id in self._running:
            return CommandStatus.RUNNING
        # Check if in queue
        if any(c.command_id == command_id for c in self._queue):
            return CommandStatus.PENDING
        return None

    def cancel_command(self, command_id: str) -> bool:
        """Cancel pending command."""
        if command_id in self._running:
            self._running[command_id].cancel()
            return True
        # Try to remove from queue
        self._queue = [c for c in self._queue if c.command_id != command_id]
        return False

    def get_queue_size(self) -> int:
        """Get pending queue size."""
        return len(self._queue)

    def get_running_count(self) -> int:
        """Get running command count."""
        return len(self._running)

    def get_stats(self) -> Dict[str, Any]:
        """Get handler statistics."""
        completed = sum(
            1 for r in self._results.values() if r.status == CommandStatus.COMPLETED
        )
        failed = sum(
            1 for r in self._results.values() if r.status == CommandStatus.FAILED
        )
        avg_duration = sum(
            r.duration for r in self._results.values() if r.duration > 0
        ) / max(completed, 1)

        return {
            "queued": self.get_queue_size(),
            "running": self.get_running_count(),
            "completed": completed,
            "failed": failed,
            "avg_duration": avg_duration,
            "total_commands": len(self._results),
        }

    def subscribe_to_completion(self, command_id: str, callback: Callable) -> None:
        """Subscribe to command completion."""
        if command_id not in self._completion_callbacks:
            self._completion_callbacks[command_id] = []
        self._completion_callbacks[command_id].append(callback)

    def _notify_completion(self, command_id: str, result: CommandResult) -> None:
        """Notify completion subscribers."""
        if command_id in self._completion_callbacks:
            for callback in self._completion_callbacks[command_id]:
                try:
                    callback(result)
                except Exception:
                    pass
