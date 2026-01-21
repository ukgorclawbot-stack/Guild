#!/usr/bin/env python3
"""
Pipeline State Machine Example - AAS-241

This script demonstrates how to use the Pipeline State Machine for managing
batch processing pipelines with Merlin integration.

Features demonstrated:
- Creating pipelines from templates
- Custom pipeline creation
- Pipeline execution and monitoring
- Error handling and recovery
- Integration with existing infrastructure
"""

import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict

from loguru import logger

# Add the project root to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.pipeline_manager import create_pipeline_manager  # noqa: E402
from core.pipeline_state_machine import PipelineType  # noqa: E402
from core.config import Config  # noqa: E402


class PipelineExample:
    """Example demonstrating pipeline state machine usage."""

    def __init__(self):
        self.config = Config()
        self.pipeline_manager = None

    async def initialize(self):
        """Initialize the pipeline manager."""
        logger.info("Initializing Pipeline Example...")

        # Create pipeline manager
        self.pipeline_manager = create_pipeline_manager(self.config)

        # Wait for initialization
        await asyncio.sleep(2)

        # Verify initialization
        status = self.pipeline_manager.get_status()
        logger.info(f"Pipeline Manager Status: {json.dumps(status, indent=2)}")

        if status["merlin_available"]:
            logger.success("✅ Merlin integration available")
        else:
            logger.warning("⚠️ Merlin integration not available")

    async def example_1_batch_processing(self):
        """Example 1: Standard batch processing."""
        logger.info("\n" + "=" * 60)
        logger.info("EXAMPLE 1: Standard Batch Processing")
        logger.info("=" * 60)

        # Create sample task data
        task_data = [
            {
                "id": "batch-task-1",
                "prompt": "Write a Python function to implement bubble sort",
                "custom_id": "bubble_sort_task",
            },
            {
                "id": "batch-task-2",
                "prompt": "Create a REST API endpoint for user registration",
                "custom_id": "user_api_task",
            },
            {
                "id": "batch-task-3",
                "prompt": "Design a database schema for an e-commerce platform",
                "custom_id": "ecommerce_schema_task",
            },
        ]

        try:
            # Create pipeline from template
            pipeline_id = await self.pipeline_manager.create_pipeline_from_template(
                template_id="standard-batch-processing",  # This will be created by default
                task_data=task_data,
                overrides={"batch_size": 2, "priority": "normal"},
            )

            logger.info(f"Created batch pipeline: {pipeline_id}")

            # Monitor pipeline progress
            await self._monitor_pipeline(pipeline_id)

            # Execute pipeline
            logger.info("Executing batch pipeline...")
            result = await self.pipeline_manager.execute_pipeline(pipeline_id)

            # Display results
            self._display_results(result)

        except Exception as e:
            logger.error(f"Batch processing example failed: {e}")

    async def example_2_parallel_processing(self):
        """Example 2: Merlin parallel processing."""
        logger.info("\n" + "=" * 60)
        logger.info("EXAMPLE 2: Merlin Parallel Processing")
        logger.info("=" * 60)

        if not self.pipeline_manager.get_status()["merlin_available"]:
            logger.warning(
                "Skipping parallel processing example - Merlin not available"
            )
            return

        # Create sample task data for parallel processing
        task_data = [
            {
                "id": "parallel-task-1",
                "prompt": "Analyze the performance implications of using microservices",
                "custom_id": "microservices_analysis",
            },
            {
                "id": "parallel-task-2",
                "prompt": "Compare SQL vs NoSQL databases for different use cases",
                "custom_id": "database_comparison",
            },
            {
                "id": "parallel-task-3",
                "prompt": "Explain the benefits of containerization with Docker",
                "custom_id": "docker_benefits",
            },
        ]

        try:
            # Create custom parallel pipeline
            pipeline_id = await self.pipeline_manager.create_custom_pipeline(
                name="Parallel Analysis Pipeline",
                pipeline_type=PipelineType.PARALLEL,
                task_data=task_data,
                config_overrides={
                    "enable_merlin": True,
                    "enable_parallel": True,
                    "merlin_strategy": "voting",
                    "priority": "high",
                    "timeout_seconds": 1800,
                },
            )

            logger.info(f"Created parallel pipeline: {pipeline_id}")

            # Monitor pipeline progress
            await self._monitor_pipeline(pipeline_id)

            # Execute pipeline
            logger.info("Executing parallel pipeline...")
            result = await self.pipeline_manager.execute_pipeline(pipeline_id)

            # Display results
            self._display_results(result)

        except Exception as e:
            logger.error(f"Parallel processing example failed: {e}")

    async def example_3_streaming_processing(self):
        """Example 3: Merlin streaming processing."""
        logger.info("\n" + "=" * 60)
        logger.info("EXAMPLE 3: Merlin Streaming Processing")
        logger.info("=" * 60)

        if not self.pipeline_manager.get_status()["merlin_available"]:
            logger.warning(
                "Skipping streaming processing example - Merlin not available"
            )
            return

        # Create sample task data for streaming
        task_data = [
            {
                "id": "stream-task-1",
                "prompt": "Generate a step-by-step tutorial for setting up a development environment",
                "custom_id": "dev_env_tutorial",
            }
        ]

        try:
            # Create streaming pipeline
            pipeline_id = await self.pipeline_manager.create_custom_pipeline(
                name="Streaming Tutorial Pipeline",
                pipeline_type=PipelineType.STREAMING,
                task_data=task_data,
                config_overrides={
                    "enable_merlin": True,
                    "enable_streaming": True,
                    "priority": "urgent",
                    "timeout_seconds": 900,
                },
            )

            logger.info(f"Created streaming pipeline: {pipeline_id}")

            # Monitor pipeline progress
            await self._monitor_pipeline(pipeline_id)

            # Execute pipeline
            logger.info("Executing streaming pipeline...")
            result = await self.pipeline_manager.execute_pipeline(pipeline_id)

            # Display results
            self._display_results(result)

        except Exception as e:
            logger.error(f"Streaming processing example failed: {e}")

    async def example_4_error_handling(self):
        """Example 4: Error handling and recovery."""
        logger.info("\n" + "=" * 60)
        logger.info("EXAMPLE 4: Error Handling and Recovery")
        logger.info("=" * 60)

        # Create task data that might cause issues
        task_data = [
            {
                "id": "error-task-1",
                "prompt": "",  # Empty prompt - might cause error
                "custom_id": "empty_prompt_task",
            },
            {
                "id": "error-task-2",
                "prompt": "This is a normal task to test recovery",
                "custom_id": "normal_recovery_task",
            },
        ]

        try:
            # Create pipeline with retry configuration
            pipeline_id = await self.pipeline_manager.create_custom_pipeline(
                name="Error Handling Test Pipeline",
                pipeline_type=PipelineType.BATCH,
                task_data=task_data,
                config_overrides={
                    "max_retries": 2,
                    "auto_retry": True,
                    "timeout_seconds": 300,
                },
            )

            logger.info(f"Created error test pipeline: {pipeline_id}")

            # Execute pipeline (expect some errors)
            logger.info("Executing error test pipeline...")
            result = await self.pipeline_manager.execute_pipeline(pipeline_id)

            # Display results
            self._display_results(result)

            # Show error handling
            if result["status"] == "completed":
                logger.success(
                    "✅ Pipeline completed despite errors (recovery successful)"
                )
            elif result["status"] == "failed":
                logger.warning("⚠️ Pipeline failed (error handling tested)")

        except Exception as e:
            logger.error(f"Error handling example failed: {e}")

    async def example_5_monitoring_and_metrics(self):
        """Example 5: Monitoring and metrics collection."""
        logger.info("\n" + "=" * 60)
        logger.info("EXAMPLE 5: Monitoring and Metrics")
        logger.info("=" * 60)

        # Get comprehensive metrics
        metrics = self.pipeline_manager.get_metrics()
        logger.info("Pipeline Metrics:")
        logger.info(json.dumps(metrics, indent=2))

        # Get all pipeline templates
        templates = self.pipeline_manager.get_templates()
        logger.info(f"\nAvailable Templates: {len(templates)}")
        for template in templates:
            logger.info(f"  - {template['name']} ({template['pipeline_type']})")

        # Get execution history
        history = self.pipeline_manager.get_execution_history(limit=5)
        logger.info(f"\nRecent Executions: {len(history)}")
        for execution in history:
            logger.info(
                f"  - {execution['pipeline_id']}: {execution['status']} "
                f"({execution['duration']:.2f}s)"
                if execution["duration"]
                else f"  - {execution['pipeline_id']}: {execution['status']}"
            )

    async def _monitor_pipeline(self, pipeline_id: str):
        """Monitor pipeline progress."""
        logger.info(f"Monitoring pipeline {pipeline_id}...")

        # Monitor for a few seconds to show state changes
        for _ in range(10):
            status = self.pipeline_manager.get_pipeline_status(pipeline_id)
            if status:
                logger.info(
                    f"  State: {status['state']} | "
                    f"Tasks: {status['metrics']['tasks_processed']} | "
                    f"Errors: {status['metrics']['error_count']}"
                )

            await asyncio.sleep(1)

    def _display_results(self, result: Dict[str, Any]):
        """Display pipeline execution results."""
        logger.info("\n📊 Pipeline Results:")
        logger.info(f"  Status: {result['status']}")
        logger.info(f"  Pipeline ID: {result['pipeline_id']}")

        if "metrics" in result:
            metrics = result["metrics"]
            logger.info(f"  Tasks Processed: {metrics.get('tasks_processed', 0)}")
            logger.info(f"  Tasks Completed: {metrics.get('tasks_completed', 0)}")
            logger.info(f"  Tasks Failed: {metrics.get('tasks_failed', 0)}")
            logger.info(f"  Duration: {metrics.get('duration', 0):.2f}s")
            logger.info(f"  Success Rate: {metrics.get('success_rate', 0):.1f}%")
            logger.info(f"  Throughput: {metrics.get('throughput', 0):.2f} tasks/s")

        if "error" in result:
            logger.error(f"  Error: {result['error']}")

    async def cleanup(self):
        """Clean up resources."""
        logger.info("\nCleaning up...")

        # Cancel any active pipelines
        all_status = self.pipeline_manager.get_all_pipelines_status()
        for status in all_status:
            if status and status["state"] not in ["COMPLETED", "FAILED", "CANCELLED"]:
                pipeline_id = status["pipeline_id"]
                logger.info(f"Cancelling active pipeline: {pipeline_id}")
                await self.pipeline_manager.cancel_pipeline(pipeline_id)

        logger.info("Cleanup complete")


async def main():
    """Main example runner."""
    # Configure logging
    logger.remove()
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO",
    )

    logger.info("🚀 Starting Pipeline State Machine Examples")
    logger.info("=" * 60)

    example = PipelineExample()

    try:
        # Initialize
        await example.initialize()

        # Run examples
        await example.example_1_batch_processing()
        await example.example_2_parallel_processing()
        await example.example_3_streaming_processing()
        await example.example_4_error_handling()
        await example.example_5_monitoring_and_metrics()

        logger.success("\n✅ All examples completed successfully!")

    except KeyboardInterrupt:
        logger.info("\n⚠️ Examples interrupted by user")
    except Exception as e:
        logger.error(f"\n❌ Examples failed: {e}")
    finally:
        # Cleanup
        await example.cleanup()

        logger.info("\n👋 Pipeline State Machine Examples finished")


if __name__ == "__main__":
    # Run the examples
    asyncio.run(main())
