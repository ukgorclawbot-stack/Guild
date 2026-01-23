"""Tests for Async Command Handler."""

import pytest
import asyncio
from core.async_command_handler import AsyncCommandHandler, CommandStatus


@pytest.mark.asyncio
async def test_register_handler():
    """Test registering command handler."""
    handler = AsyncCommandHandler()

    async def dummy_command():
        return "result"

    handler.register_handler("test", dummy_command)
    assert "test" in handler._handlers


@pytest.mark.asyncio
async def test_submit_command():
    """Test submitting command."""
    handler = AsyncCommandHandler()

    async def dummy_command():
        return "result"

    handler.register_handler("test", dummy_command)
    command_id = handler.submit_command("test")

    assert command_id is not None
    assert handler.get_queue_size() == 1


@pytest.mark.asyncio
async def test_command_execution():
    """Test command execution."""
    handler = AsyncCommandHandler()

    async def add(a, b):
        return a + b

    handler.register_handler("add", add)
    command_id = handler.submit_command("add", args=[2, 3])

    await handler.process_commands()

    result = handler.get_result(command_id)
    assert result.output == 5
    assert result.status == CommandStatus.COMPLETED


@pytest.mark.asyncio
async def test_command_with_kwargs():
    """Test command with kwargs."""
    handler = AsyncCommandHandler()

    async def greet(name, greeting="Hello"):
        return f"{greeting}, {name}!"

    handler.register_handler("greet", greet)
    command_id = handler.submit_command(
        "greet", kwargs={"name": "Alice", "greeting": "Hi"}
    )

    await handler.process_commands()

    result = handler.get_result(command_id)
    assert result.output == "Hi, Alice!"


@pytest.mark.asyncio
async def test_command_timeout():
    """Test command timeout."""
    handler = AsyncCommandHandler()

    async def slow_command():
        await asyncio.sleep(2)
        return "done"

    handler.register_handler("slow", slow_command)
    command_id = handler.submit_command("slow", timeout=0.1)

    await handler.process_commands()

    result = handler.get_result(command_id)
    assert result.status == CommandStatus.FAILED
    assert "timeout" in result.error.lower()


@pytest.mark.asyncio
async def test_command_failure():
    """Test command failure."""
    handler = AsyncCommandHandler()

    async def failing_command():
        raise ValueError("Something went wrong")

    handler.register_handler("fail", failing_command)
    command_id = handler.submit_command("fail")

    await handler.process_commands()

    result = handler.get_result(command_id)
    assert result.status == CommandStatus.FAILED


@pytest.mark.asyncio
async def test_priority_ordering():
    """Test command priority ordering."""
    handler = AsyncCommandHandler(max_concurrent=1)
    execution_order = []

    async def track_execution(name):
        execution_order.append(name)
        return name

    handler.register_handler("track", track_execution)
    handler.submit_command("track", args=["low"], priority=1)
    handler.submit_command("track", args=["high"], priority=10)
    handler.submit_command("track", args=["med"], priority=5)

    await handler.process_commands()

    assert execution_order[0] == "high"


@pytest.mark.asyncio
async def test_concurrent_limit():
    """Test concurrent execution limit."""
    handler = AsyncCommandHandler(max_concurrent=2)

    async def dummy():
        await asyncio.sleep(0.1)
        return "done"

    handler.register_handler("dummy", dummy)
    for _ in range(5):
        handler.submit_command("dummy")

    await handler.process_commands()

    assert len(handler._results) == 5


@pytest.mark.asyncio
async def test_get_status():
    """Test getting command status."""
    handler = AsyncCommandHandler()

    async def quick_command():
        return "done"

    handler.register_handler("quick", quick_command)
    command_id = handler.submit_command("quick")

    assert handler.get_status(command_id) == CommandStatus.PENDING
    await handler.process_commands()
    assert handler.get_status(command_id) == CommandStatus.COMPLETED


@pytest.mark.asyncio
async def test_get_stats():
    """Test getting handler statistics."""
    handler = AsyncCommandHandler()

    async def dummy():
        return "done"

    handler.register_handler("dummy", dummy)
    handler.submit_command("dummy")
    handler.submit_command("dummy")

    await handler.process_commands()

    stats = handler.get_stats()
    assert stats["completed"] == 2
    assert stats["failed"] == 0


@pytest.mark.asyncio
async def test_invalid_handler():
    """Test invalid handler submission."""
    handler = AsyncCommandHandler()

    with pytest.raises(ValueError):
        handler.submit_command("nonexistent")


@pytest.mark.asyncio
async def test_command_duration():
    """Test command duration tracking."""
    handler = AsyncCommandHandler()

    async def timed_command():
        await asyncio.sleep(0.05)
        return "done"

    handler.register_handler("timed", timed_command)
    command_id = handler.submit_command("timed")

    await handler.process_commands()

    result = handler.get_result(command_id)
    assert result.duration > 0.04


@pytest.mark.asyncio
async def test_subscription():
    """Test subscription to completion."""
    handler = AsyncCommandHandler()
    completed_results = []

    async def dummy():
        return "done"

    def on_complete(result):
        completed_results.append(result)

    handler.register_handler("dummy", dummy)
    command_id = handler.submit_command("dummy")
    handler.subscribe_to_completion(command_id, on_complete)

    await handler.process_commands()

    assert len(completed_results) == 1
