"""Property-based tests for batch processing optimization."""

import asyncio
import importlib.util
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_MODULE_PATH = _ROOT / "core" / "optimization" / "batch_processor.py"
_SPEC = importlib.util.spec_from_file_location(
    "optimization_batch_processor", _MODULE_PATH
)
_module = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_module)

BatchProcessingEngine = _module.BatchProcessingEngine
BatchConfiguration = _module.BatchConfiguration
BatchState = _module.BatchState
BatchOperation = _module.BatchOperation
OperationType = _module.OperationType


# Feature: optimization-plan, Property 17: Batch Processing Aggregation
@given(operation_count=st.integers(min_value=2, max_value=8))
@settings(max_examples=30, deadline=None)
def test_batch_processing_aggregation_property(operation_count):
    async def _run():
        engine = BatchProcessingEngine()
        engine.register_configuration(
            BatchConfiguration(
                operation_type=OperationType.CUSTOM,
                max_batch_size=20,
                min_batch_size=1,
                batch_timeout_s=0.2,
                similarity_threshold=0.9,
                enable_similarity_batching=True,
                max_concurrent_batches=2,
            )
        )

        async def op_func(value):
            await asyncio.sleep(0.01)
            return value

        operations = [
            BatchOperation(
                operation_id=f"op_{idx}",
                operation_type=OperationType.CUSTOM,
                func=op_func,
                args=(idx,),
            )
            for idx in range(operation_count)
        ]

        await asyncio.gather(*(engine.submit_operation(op) for op in operations))

        op_ids = {op.operation_id for op in operations}
        matching_batches = [
            batch
            for batch in engine.batches.values()
            if op_ids.issubset({op.operation_id for op in batch.operations})
        ]

        return matching_batches

    matching_batches = asyncio.run(_run())

    assert matching_batches
    assert any(batch.state == BatchState.COMPLETED for batch in matching_batches)
