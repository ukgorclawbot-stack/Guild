#!/usr/bin/env python3
"""
Checkpoint verification for resource optimization and performance enhancement components.

This script performs focused validation of the key components implemented in Tasks 4-5:
- Intelligence Cache functionality
- Plugin Consolidation analysis
- LLM Backend Management
- Async Task Orchestration
- Batch Processing Engine
"""

import asyncio
import json
import logging
import sys
import time
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.optimization import (
    intelligence_cache,
    plugin_consolidation_manager,
    llm_backend_manager,
    async_orchestrator,
    batch_processor,
    TaskDefinition,
    TaskPriority,
    BatchOperation,
    OperationType,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def verify_intelligence_cache():
    """Verify intelligence cache core functionality."""
    logger.info("Verifying Intelligence Cache...")

    cache = intelligence_cache

    # Test basic operations
    cache.set("test_key", {"value": 123, "data": "test"})
    result = cache.get("test_key")

    if result != {"value": 123, "data": "test"}:
        raise AssertionError(f"Cache get/set failed: {result}")

    # Test cache statistics
    stats = cache.get_stats()
    if stats.hits == 0:
        raise AssertionError("Cache statistics not working")

    # Test cache info
    info = cache.get_cache_info()
    if "stats" not in info or "configuration" not in info:
        raise AssertionError("Cache info incomplete")

    logger.info("✓ Intelligence Cache verified")
    return True


async def verify_plugin_consolidation():
    """Verify plugin consolidation manager functionality."""
    logger.info("Verifying Plugin Consolidation Manager...")

    manager = plugin_consolidation_manager

    # Test basic functionality without requiring actual plugin files
    report = manager.generate_consolidation_report()

    if "summary" not in report or "recommendations" not in report:
        raise AssertionError("Consolidation report incomplete")

    # Test recommendations
    recommendations = manager.get_consolidation_recommendations(min_confidence=0.0)

    if not isinstance(recommendations, list):
        raise AssertionError("Recommendations should be a list")

    logger.info("✓ Plugin Consolidation Manager verified")
    return True


async def verify_llm_backend_manager():
    """Verify LLM backend manager functionality."""
    logger.info("Verifying LLM Backend Manager...")

    manager = llm_backend_manager

    # Test status retrieval
    status = manager.get_backend_status()

    if "backends" not in status or "system_memory" not in status:
        raise AssertionError("Backend status incomplete")

    # Test memory monitoring
    memory_info = manager.memory_monitor.get_system_memory_usage()

    if "total_mb" not in memory_info or "available_mb" not in memory_info:
        raise AssertionError("Memory monitoring incomplete")

    # Test optimization recommendations
    recommendations = manager.get_optimization_recommendations()

    if not isinstance(recommendations, list):
        raise AssertionError("Optimization recommendations should be a list")

    logger.info("✓ LLM Backend Manager verified")
    return True


async def verify_async_orchestrator():
    """Verify async task orchestrator functionality."""
    logger.info("Verifying Async Task Orchestrator...")

    orchestrator = async_orchestrator

    # Define a simple test function
    async def test_function(value):
        await asyncio.sleep(0.01)
        return value * 2

    # Create and submit a task
    task_def = TaskDefinition(
        task_id="checkpoint_test_task",
        name="Checkpoint Test Task",
        func=test_function,
        args=(5,),
        priority=TaskPriority.HIGH,
        timeout_s=5.0,
    )

    # Submit task and wait with shorter timeout
    task_id = orchestrator.submit_task(task_def)

    # Wait for task completion with manual checking
    max_wait = 5.0
    start_time = time.time()

    while time.time() - start_time < max_wait:
        status = orchestrator.get_task_status(task_id)
        if status and status["state"] == "completed":
            if status["result"]["success"] and status["result"]["result"] == 10:
                logger.info("✓ Async Task Orchestrator verified")
                return True
            else:
                raise AssertionError(f"Task result incorrect: {status['result']}")

        await asyncio.sleep(0.1)

    # If we get here, the task didn't complete in time
    status = orchestrator.get_task_status(task_id)
    raise AssertionError(
        f"Task did not complete in time. Status: {status['state'] if status else 'None'}"
    )


async def verify_batch_processor():
    """Verify batch processing engine functionality."""
    logger.info("Verifying Batch Processing Engine...")

    processor = batch_processor

    # Define a simple batch function
    async def batch_function(data):
        await asyncio.sleep(0.01)
        return f"processed_{data}"

    # Create and submit a batch operation
    operation = BatchOperation(
        operation_id="checkpoint_batch_op",
        operation_type=OperationType.COMPUTATION,
        func=batch_function,
        args=("test_data",),
        timeout_s=5.0,
    )

    # Submit operation and wait for result
    result = await processor.submit_operation(operation)

    if result != "processed_test_data":
        raise AssertionError(f"Batch operation result incorrect: {result}")

    # Test engine status
    status = processor.get_engine_status()

    if "statistics" not in status or "batch_counts_by_state" not in status:
        raise AssertionError("Batch engine status incomplete")

    logger.info("✓ Batch Processing Engine verified")
    return True


async def run_checkpoint_verification():
    """Run all checkpoint verifications."""
    logger.info("Starting Resource Optimization & Performance Enhancement Checkpoint")

    verifications = [
        ("Intelligence Cache", verify_intelligence_cache()),
        ("Plugin Consolidation", verify_plugin_consolidation()),
        ("LLM Backend Manager", verify_llm_backend_manager()),
        ("Async Orchestrator", verify_async_orchestrator()),
        ("Batch Processor", verify_batch_processor()),
    ]

    results = {}
    all_passed = True

    for name, verification_coro in verifications:
        try:
            logger.info(f"\n--- Verifying {name} ---")
            await verification_coro
            results[name] = {"success": True, "error": None}
            logger.info(f"✓ {name} verification passed")
        except Exception as e:
            results[name] = {"success": False, "error": str(e)}
            logger.error(f"✗ {name} verification failed: {e}")
            all_passed = False

    # Generate checkpoint report
    report = {
        "timestamp": time.time(),
        "checkpoint": "Resource Optimization & Performance Enhancement",
        "overall_success": all_passed,
        "verifications": results,
        "summary": {
            "total": len(verifications),
            "passed": sum(1 for r in results.values() if r["success"]),
            "failed": sum(1 for r in results.values() if not r["success"]),
        },
    }

    # Save checkpoint report
    report_path = (
        project_root / "artifacts" / "resource_performance_checkpoint_results.json"
    )
    report_path.parent.mkdir(exist_ok=True)

    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, default=str)

    # Print summary
    logger.info(f"\n{'='*60}")
    logger.info("RESOURCE OPTIMIZATION & PERFORMANCE ENHANCEMENT CHECKPOINT")
    logger.info(f"{'='*60}")
    logger.info(f"Total Verifications: {report['summary']['total']}")
    logger.info(f"Passed: {report['summary']['passed']}")
    logger.info(f"Failed: {report['summary']['failed']}")
    logger.info(f"Overall Success: {'✓' if all_passed else '✗'}")
    logger.info(f"Report saved to: {report_path}")

    if not all_passed:
        logger.error("\nFailed Verifications:")
        for name, result in results.items():
            if not result["success"]:
                logger.error(f"  - {name}: {result['error']}")

    return all_passed


if __name__ == "__main__":
    success = asyncio.run(run_checkpoint_verification())
    sys.exit(0 if success else 1)
