#!/usr/bin/env python3
"""
Test script for resource optimization and performance enhancement components.

This script validates the functionality of:
- Unified Intelligence Cache
- Plugin Consolidation Manager
- Dynamic LLM Backend Manager
- Async Task Orchestrator
- Batch Processing Engine
"""

import asyncio
import json
import logging
import os
import sys
import tempfile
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
    BackendConfiguration,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class TestResults:
    """Collects and reports test results."""

    def __init__(self):
        self.tests = []
        self.passed = 0
        self.failed = 0

    def add_test(self, name: str, success: bool, details: str = ""):
        """Add a test result."""
        self.tests.append(
            {
                "name": name,
                "success": success,
                "details": details,
                "timestamp": time.time(),
            }
        )

        if success:
            self.passed += 1
            logger.info(f"✓ {name}")
        else:
            self.failed += 1
            logger.error(f"✗ {name}: {details}")

    def get_summary(self) -> dict:
        """Get test summary."""
        return {
            "total_tests": len(self.tests),
            "passed": self.passed,
            "failed": self.failed,
            "success_rate": self.passed / len(self.tests) if self.tests else 0,
            "tests": self.tests,
        }


async def test_intelligence_cache():
    """Test the unified intelligence cache functionality."""
    results = TestResults()

    try:
        # Test basic cache operations
        cache = intelligence_cache

        # Test set and get
        test_key = "test_key_1"
        test_value = {"data": "test_value", "number": 42}

        cache.set(test_key, test_value)
        retrieved_value = cache.get(test_key)

        results.add_test(
            "Cache Set/Get Basic",
            retrieved_value == test_value,
            f"Expected {test_value}, got {retrieved_value}",
        )

        # Test TTL functionality
        cache.set("ttl_test", "ttl_value", ttl=0.1)  # 100ms TTL
        immediate_value = cache.get("ttl_test")

        await asyncio.sleep(0.2)  # Wait for expiration
        expired_value = cache.get("ttl_test", default="expired")

        results.add_test(
            "Cache TTL Expiration",
            immediate_value == "ttl_value" and expired_value == "expired",
            f"Immediate: {immediate_value}, Expired: {expired_value}",
        )

        # Test compression
        large_data = {"large_list": list(range(1000))}
        cache.set("compression_test", large_data)
        compressed_value = cache.get("compression_test")

        results.add_test(
            "Cache Compression",
            compressed_value == large_data,
            f"Data integrity after compression",
        )

        # Test cache statistics
        stats = cache.get_stats()
        results.add_test(
            "Cache Statistics",
            stats.hits > 0 and stats.entry_count > 0,
            f"Hits: {stats.hits}, Entries: {stats.entry_count}",
        )

        # Test cache info
        info = cache.get_cache_info()
        results.add_test(
            "Cache Info",
            "stats" in info and "configuration" in info,
            f"Info keys: {list(info.keys())}",
        )

    except Exception as e:
        results.add_test("Intelligence Cache Test", False, str(e))

    return results


async def test_plugin_consolidation():
    """Test the plugin consolidation manager functionality."""
    results = TestResults()

    try:
        # Create temporary plugin files for testing
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create test plugin files
            plugin1_content = '''
"""Test plugin 1 with basic functionality."""

def process_data(data):
    """Process some data."""
    return data.upper()

def validate_input(input_data):
    """Validate input data."""
    return isinstance(input_data, str)
'''

            plugin2_content = '''
"""Test plugin 2 with similar functionality."""

def process_data(data):
    """Process data differently."""
    return data.lower()

def validate_input(input_data):
    """Validate input."""
    return len(input_data) > 0
'''

            plugin3_content = '''
"""Test plugin 3 with different functionality."""

import numpy as np

def calculate_metrics(values):
    """Calculate statistical metrics."""
    return {
        'mean': np.mean(values),
        'std': np.std(values)
    }

def generate_report(metrics):
    """Generate a report."""
    return f"Mean: {metrics['mean']}, Std: {metrics['std']}"
'''

            # Write plugin files
            plugin_dir = Path(temp_dir) / "test_plugins"
            plugin_dir.mkdir()

            (plugin_dir / "plugin1.py").write_text(plugin1_content)
            (plugin_dir / "plugin2.py").write_text(plugin2_content)
            (plugin_dir / "plugin3.py").write_text(plugin3_content)

            # Test plugin consolidation manager
            manager = plugin_consolidation_manager
            manager.plugin_directories = [str(plugin_dir)]

            # Test plugin scanning
            plugins = manager.scan_plugins()
            results.add_test(
                "Plugin Scanning",
                len(plugins) == 3,
                f"Found {len(plugins)} plugins, expected 3",
            )

            # Test consolidation report generation
            report = manager.generate_consolidation_report()
            results.add_test(
                "Consolidation Report Generation",
                "summary" in report and "recommendations" in report,
                f"Report keys: {list(report.keys())}",
            )

            # Test consolidation recommendations
            recommendations = manager.get_consolidation_recommendations(
                min_confidence=0.1
            )
            results.add_test(
                "Consolidation Recommendations",
                isinstance(recommendations, list),
                f"Got {len(recommendations)} recommendations",
            )

            # Test safety validation
            if recommendations:
                safety = manager.validate_consolidation_safety(recommendations[0])
                results.add_test(
                    "Safety Validation",
                    "safety_score" in safety,
                    f"Safety keys: {list(safety.keys())}",
                )

    except Exception as e:
        results.add_test("Plugin Consolidation Test", False, str(e))

    return results


async def test_llm_backend_manager():
    """Test the dynamic LLM backend manager functionality."""
    results = TestResults()

    try:
        manager = llm_backend_manager

        # Create a mock backend configuration
        class MockLLMBackend:
            def __init__(self, model_name="test_model"):
                self.model_name = model_name
                self.loaded = True

            async def generate(self, prompt):
                await asyncio.sleep(0.01)  # Simulate processing
                return f"Response to: {prompt}"

            async def cleanup(self):
                self.loaded = False

        # Register a test backend configuration
        config = BackendConfiguration(
            name="test_backend",
            module_path="__main__",
            class_name="MockLLMBackend",
            init_params={"model_name": "test_model"},
            memory_limit_mb=100.0,
            preload=False,
        )

        # Note: We can't actually test loading since MockLLMBackend isn't in a real module
        # But we can test the configuration and status functionality

        # Test backend status
        status = manager.get_backend_status()
        results.add_test(
            "Backend Status",
            "backends" in status and "system_memory" in status,
            f"Status keys: {list(status.keys())}",
        )

        # Test memory monitoring
        memory_info = manager.memory_monitor.get_system_memory_usage()
        results.add_test(
            "Memory Monitoring",
            "total_mb" in memory_info and "available_mb" in memory_info,
            f"Memory info: {list(memory_info.keys())}",
        )

        # Test memory pressure calculation
        pressure = manager.memory_monitor.get_memory_pressure()
        results.add_test(
            "Memory Pressure", 0.0 <= pressure <= 1.0, f"Pressure: {pressure}"
        )

        # Test optimization recommendations
        recommendations = manager.get_optimization_recommendations()
        results.add_test(
            "Optimization Recommendations",
            isinstance(recommendations, list),
            f"Got {len(recommendations)} recommendations",
        )

    except Exception as e:
        results.add_test("LLM Backend Manager Test", False, str(e))

    return results


async def test_async_orchestrator():
    """Test the async task orchestrator functionality."""
    results = TestResults()

    try:
        orchestrator = async_orchestrator

        # Define test functions
        async def async_task(value, delay=0.01):
            await asyncio.sleep(delay)
            return value * 2

        def sync_task(value):
            return value + 10

        # Test single task submission and execution
        task_def = TaskDefinition(
            task_id="test_task_1",
            name="Test Async Task",
            func=async_task,
            args=(5,),
            priority=TaskPriority.NORMAL,
            timeout_s=5.0,
        )

        task_id = orchestrator.submit_task(task_def)
        result = await orchestrator.wait_for_task(task_id, timeout=10.0)

        results.add_test(
            "Single Task Execution",
            result.success and result.result == 10,
            f"Expected 10, got {result.result if result.success else result.error}",
        )

        # Test batch task submission with dependencies
        task_defs = [
            TaskDefinition(
                task_id="batch_task_1",
                name="Batch Task 1",
                func=sync_task,
                args=(1,),
                priority=TaskPriority.HIGH,
            ),
            TaskDefinition(
                task_id="batch_task_2",
                name="Batch Task 2",
                func=sync_task,
                args=(2,),
                dependencies={"batch_task_1"},
                priority=TaskPriority.NORMAL,
            ),
            TaskDefinition(
                task_id="batch_task_3",
                name="Batch Task 3",
                func=async_task,
                args=(3,),
                dependencies={"batch_task_1"},
                priority=TaskPriority.LOW,
            ),
        ]

        task_ids = orchestrator.submit_batch(task_defs)
        batch_results = await orchestrator.wait_for_batch(task_ids, timeout=15.0)

        all_successful = all(result.success for result in batch_results.values())
        results.add_test(
            "Batch Task Execution",
            all_successful and len(batch_results) == 3,
            f"Results: {[(k, v.result if v.success else v.error) for k, v in batch_results.items()]}",
        )

        # Test orchestrator status
        status = orchestrator.get_orchestrator_status()
        results.add_test(
            "Orchestrator Status",
            "statistics" in status and "task_counts" in status,
            f"Status keys: {list(status.keys())}",
        )

        # Test task status retrieval
        task_status = orchestrator.get_task_status("test_task_1")
        results.add_test(
            "Task Status Retrieval",
            task_status is not None and task_status["state"] == "completed",
            f"Task status: {task_status['state'] if task_status else 'None'}",
        )

    except Exception as e:
        results.add_test("Async Orchestrator Test", False, str(e))

    return results


async def test_batch_processor():
    """Test the batch processing engine functionality."""
    results = TestResults()

    try:
        processor = batch_processor

        # Define test functions
        async def batch_api_call(endpoint, data):
            await asyncio.sleep(0.01)  # Simulate network delay
            return f"Response from {endpoint}: {data}"

        def batch_computation(numbers):
            return sum(numbers)

        # Test individual operation submission
        operation = BatchOperation(
            operation_id="test_op_1",
            operation_type=OperationType.API_REQUEST,
            func=batch_api_call,
            args=("/test", {"key": "value"}),
            timeout_s=5.0,
        )

        result = await processor.submit_operation(operation)
        results.add_test(
            "Single Operation Processing",
            "Response from /test" in str(result),
            f"Result: {result}",
        )

        # Test batch operation submission (similar operations)
        operations = []
        for i in range(5):
            op = BatchOperation(
                operation_id=f"batch_op_{i}",
                operation_type=OperationType.COMPUTATION,
                func=batch_computation,
                args=([i, i + 1, i + 2],),
                timeout_s=5.0,
            )
            operations.append(op)

        # Submit operations concurrently
        tasks = [processor.submit_operation(op) for op in operations]
        batch_results = await asyncio.gather(*tasks)

        expected_results = [sum([i, i + 1, i + 2]) for i in range(5)]
        actual_results = list(batch_results)

        results.add_test(
            "Batch Operation Processing",
            actual_results == expected_results,
            f"Expected: {expected_results}, Got: {actual_results}",
        )

        # Test engine status
        status = processor.get_engine_status()
        results.add_test(
            "Batch Engine Status",
            "statistics" in status and "batch_counts_by_state" in status,
            f"Status keys: {list(status.keys())}",
        )

        # Test batch cleanup
        cleaned_count = processor.cleanup_completed_batches(
            max_age_hours=0
        )  # Clean all
        results.add_test(
            "Batch Cleanup", cleaned_count >= 0, f"Cleaned {cleaned_count} batches"
        )

    except Exception as e:
        results.add_test("Batch Processor Test", False, str(e))

    return results


async def run_integration_tests():
    """Run integration tests across all components."""
    results = TestResults()

    try:
        # Test cache integration with batch processor
        cache = intelligence_cache

        # Cache some batch results
        cache.set("batch_result_1", {"processed": True, "count": 100})
        cache.set("batch_result_2", {"processed": True, "count": 200})

        # Retrieve and verify
        result1 = cache.get("batch_result_1")
        result2 = cache.get("batch_result_2")

        results.add_test(
            "Cache-Batch Integration",
            result1["count"] == 100 and result2["count"] == 200,
            f"Results: {result1}, {result2}",
        )

        # Test orchestrator with batch processor
        async def cached_operation(key, value):
            # Store in cache and return
            cache.set(key, value)
            return cache.get(key)

        task_def = TaskDefinition(
            task_id="integration_task",
            name="Cache Integration Task",
            func=cached_operation,
            args=("integration_key", {"integration": "test"}),
            priority=TaskPriority.HIGH,
        )

        orchestrator = async_orchestrator
        task_id = orchestrator.submit_task(task_def)
        result = await orchestrator.wait_for_task(task_id, timeout=10.0)

        results.add_test(
            "Orchestrator-Cache Integration",
            result.success and result.result["integration"] == "test",
            f"Result: {result.result if result.success else result.error}",
        )

    except Exception as e:
        results.add_test("Integration Tests", False, str(e))

    return results


async def main():
    """Run all tests and generate report."""
    logger.info("Starting Resource Optimization and Performance Enhancement Tests")

    # Run all test suites
    test_suites = [
        ("Intelligence Cache", test_intelligence_cache()),
        ("Plugin Consolidation", test_plugin_consolidation()),
        ("LLM Backend Manager", test_llm_backend_manager()),
        ("Async Orchestrator", test_async_orchestrator()),
        ("Batch Processor", test_batch_processor()),
        ("Integration Tests", run_integration_tests()),
    ]

    all_results = TestResults()
    suite_summaries = {}

    for suite_name, test_coro in test_suites:
        logger.info(f"\n--- Running {suite_name} Tests ---")

        try:
            suite_results = await test_coro
            suite_summary = suite_results.get_summary()
            suite_summaries[suite_name] = suite_summary

            # Add to overall results
            for test in suite_results.tests:
                all_results.add_test(
                    f"{suite_name}: {test['name']}", test["success"], test["details"]
                )

            logger.info(
                f"{suite_name}: {suite_summary['passed']}/{suite_summary['total_tests']} passed"
            )

        except Exception as e:
            logger.error(f"Test suite {suite_name} failed: {e}")
            all_results.add_test(f"{suite_name} Suite", False, str(e))

    # Generate final report
    overall_summary = all_results.get_summary()

    report = {
        "timestamp": time.time(),
        "overall_summary": overall_summary,
        "suite_summaries": suite_summaries,
        "success": overall_summary["failed"] == 0,
    }

    # Save report
    report_path = (
        project_root
        / "artifacts"
        / "resource_performance_optimization_test_results.json"
    )
    report_path.parent.mkdir(exist_ok=True)

    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, default=str)

    # Print summary
    logger.info(f"\n{'='*60}")
    logger.info("RESOURCE OPTIMIZATION & PERFORMANCE ENHANCEMENT TEST SUMMARY")
    logger.info(f"{'='*60}")
    logger.info(f"Total Tests: {overall_summary['total_tests']}")
    logger.info(f"Passed: {overall_summary['passed']}")
    logger.info(f"Failed: {overall_summary['failed']}")
    logger.info(f"Success Rate: {overall_summary['success_rate']:.1%}")
    logger.info(f"Report saved to: {report_path}")

    if overall_summary["failed"] > 0:
        logger.error("\nFailed Tests:")
        for test in all_results.tests:
            if not test["success"]:
                logger.error(f"  - {test['name']}: {test['details']}")

    return report["success"]


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
