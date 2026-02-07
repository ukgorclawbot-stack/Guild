"""Property-based tests for async task orchestration optimization."""

import asyncio
import importlib.util
import time
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_MODULE_PATH = _ROOT / "core" / "optimization" / "async_orchestrator.py"
_SPEC = importlib.util.spec_from_file_location(
    "optimization_async_orchestrator", _MODULE_PATH
)
_module = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_module)

AsyncTaskOrchestrator = _module.AsyncTaskOrchestrator
TaskDefinition = _module.TaskDefinition


@given(
    delay1=st.floats(min_value=0.05, max_value=0.15),
    delay2=st.floats(min_value=0.05, max_value=0.15),
)
@settings(max_examples=25, deadline=None)
def test_async_task_execution_property(delay1, delay2):
    async def _run():
        orchestrator = AsyncTaskOrchestrator(max_concurrent_tasks=2)
        start = time.monotonic()

        async def sleeper(delay):
            await asyncio.sleep(delay)
            return delay

        async def quick_op():
            await asyncio.sleep(0.005)
            return time.monotonic()

        task1 = TaskDefinition(
            task_id="task_a", name="task_a", func=sleeper, args=(delay1,)
        )
        task2 = TaskDefinition(
            task_id="task_b", name="task_b", func=sleeper, args=(delay2,)
        )

        orchestrator.submit_task(task1)
        orchestrator.submit_task(task2)

        quick_task = asyncio.create_task(quick_op())
        quick_time = await quick_task

        await orchestrator.wait_for_batch([task1.task_id, task2.task_id], timeout=5.0)
        end_time = time.monotonic()

        await orchestrator.shutdown()
        return quick_time - start, end_time - start

    quick_elapsed, total_elapsed = asyncio.run(_run())

    # Quick operation should complete before the batch finishes.
    assert quick_elapsed < total_elapsed


@given(
    delay1=st.floats(min_value=0.05, max_value=0.2),
    delay2=st.floats(min_value=0.05, max_value=0.2),
)
@settings(max_examples=25, deadline=None)
def test_concurrent_operation_execution_property(delay1, delay2):
    async def _run():
        orchestrator = AsyncTaskOrchestrator(max_concurrent_tasks=2)
        start = time.monotonic()

        async def sleeper(delay):
            await asyncio.sleep(delay)
            return delay

        task1 = TaskDefinition(
            task_id="task_c", name="task_c", func=sleeper, args=(delay1,)
        )
        task2 = TaskDefinition(
            task_id="task_d", name="task_d", func=sleeper, args=(delay2,)
        )

        orchestrator.submit_task(task1)
        orchestrator.submit_task(task2)

        await orchestrator.wait_for_batch([task1.task_id, task2.task_id], timeout=5.0)
        end_time = time.monotonic()

        await orchestrator.shutdown()
        return end_time - start

    elapsed = asyncio.run(_run())
    expected = max(delay1, delay2) + 0.1  # allow overhead

    assert elapsed <= expected
