"""
Stress Test Stability Script

This script exercises the stability framework by simulating high-concurrency
and failure-heavy workloads across the 30 wrapped plugins.
"""

import asyncio
import random
import logging
import time
import os
from typing import Any, Dict, List
from concurrent.futures import ThreadPoolExecutor

# Add workspace root to sys.path to ensure core module is findable
import sys

sys.path.append(os.getcwd())

from core.plugin_stability_integration import (
    get_integration_engine,
    stable_execute,
    initialize_stability,
    WRAPPED_PLUGINS,
)
from core.stability_framework import ErrorCategory, ErrorSeverity

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("StressTestStability")


class SimulatedPluginError(Exception):
    """Exception raised by simulated plugin operations."""

    pass


def simulated_operation(plugin_name: str, failure_rate: float = 0.3) -> str:
    """
    A simulated plugin operation that fails with a given probability.
    """
    # Simulate some work
    time.sleep(random.uniform(0.01, 0.1))

    if random.random() < failure_rate:
        error_type = random.choice(
            [
                "Connection refused",
                "Timeout reached",
                "Authentication failed",
                "Resource exhausted",
                "Internal server error",
            ]
        )
        raise SimulatedPluginError(f"Simulated error in {plugin_name}: {error_type}")

    return f"Success from {plugin_name}"


async def run_stress_test(
    iterations: int = 100, concurrency: int = 10, failure_rate: float = 0.4
):
    """
    Runs the stress test across all wrapped plugins.
    """
    logger.info(
        f"Starting stress test with {iterations} iterations, concurrency={concurrency}, failure_rate={failure_rate}"
    )

    # Initialize stability framework
    init_results = initialize_stability()
    loaded_plugins = [p for p, status in init_results.items() if status]
    logger.info(f"Loaded {len(loaded_plugins)} plugins for testing.")

    # We will use all WRAPPED_PLUGINS to exercise the system fully,
    # even if they aren't fully loaded (it will use default classifier/fallbacks)
    test_plugins = WRAPPED_PLUGINS

    engine = get_integration_engine()

    semaphore = asyncio.Semaphore(concurrency)

    async def task(i: int):
        async with semaphore:
            plugin_name = random.choice(test_plugins)
            operation = random.choice(["query", "execute", "connect", "sync"])

            try:
                # We use a lambda to wrap the simulated operation for stable_execute
                result = await asyncio.to_thread(
                    stable_execute,
                    plugin_name,
                    simulated_operation,
                    plugin_name,
                    failure_rate=failure_rate,
                    operation=operation,
                )
                return result
            except Exception as e:
                logger.error(f"Task {i} failed even with stability wrapper: {e}")
                return None

    start_time = time.time()
    tasks = [task(i) for i in range(iterations)]
    results = await asyncio.gather(*tasks)
    end_time = time.time()

    duration = end_time - start_time
    metrics = engine.get_metrics()

    logger.info("\n--- Stress Test Results ---")
    logger.info(f"Duration: {duration:.2f} seconds")
    logger.info(f"Total Executions: {metrics['total_executions']}")
    logger.info(f"Successful Executions: {metrics['successful_executions']}")
    logger.info(f"Failed Executions (Original): {metrics['failed_executions']}")
    logger.info(f"Fallback Activations: {metrics['fallback_activations']}")

    if metrics["total_executions"] > 0:
        logger.info(
            f"Success Rate (including fallbacks): {metrics['successful_executions'] / metrics['total_executions']:.2%}"
        )

    logger.info("\nErrors by Category:")
    for cat, count in metrics["errors_by_category"].items():
        logger.info(f"  {cat}: {count}")

    logger.info("\nErrors by Plugin (Top 5):")
    sorted_plugins = sorted(
        metrics["errors_by_plugin"].items(), key=lambda x: x[1], reverse=True
    )
    for plugin, count in sorted_plugins[:5]:
        logger.info(f"  {plugin}: {count}")

    # Export for Lane D
    lane_d_export = engine.get_lane_d_export()
    logger.info("\nLane D Export Preview (first 500 chars):")
    logger.info(str(lane_d_export)[:500] + "...")


if __name__ == "__main__":
    import sys

    # Default parameters
    iterations = 200
    concurrency = 20
    failure_rate = 0.5

    if len(sys.argv) > 1:
        iterations = int(sys.argv[1])
    if len(sys.argv) > 2:
        concurrency = int(sys.argv[2])
    if len(sys.argv) > 3:
        failure_rate = float(sys.argv[3])

    asyncio.run(run_stress_test(iterations, concurrency, failure_rate))
