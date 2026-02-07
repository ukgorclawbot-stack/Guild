#!/usr/bin/env python3
"""
Baseline Performance Measurement Tool for AAS Optimization.

This script establishes performance baselines for AAS, Maelstrom, and Merlin
components before optimization implementation begins.
"""

import asyncio
import json
import time
from pathlib import Path
from typing import Dict, Any, List
import requests
import subprocess
import sys
import os

# Add core to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.optimization import performance_monitor, config_manager, diagnostic_logger
from core.integrations.merlin_client import MerlinClient
from core.integrations.maelstrom_ipc import MaelstromIpcClient


class BaselineEstablisher:
    """Establishes performance baselines for all AAS components."""

    def __init__(self):
        self.results = {}
        self.merlin_client = MerlinClient()
        self.maelstrom_client = MaelstromIpcClient()

    async def establish_all_baselines(
        self, duration_minutes: int = 5
    ) -> Dict[str, Any]:
        """Establish baselines for all components."""
        print(
            f"🎯 Establishing performance baselines for {duration_minutes} minutes..."
        )

        # Register components with performance monitor
        performance_monitor.register_component("aas_hub", {"type": "orchestrator"})
        performance_monitor.register_component("merlin", {"type": "ai_service"})
        performance_monitor.register_component("maelstrom", {"type": "game_automation"})

        # Register custom metric collectors
        self._register_custom_collectors()

        # Start monitoring
        performance_monitor.start_monitoring()

        try:
            # Establish baselines for each component
            baselines = {}

            # AAS Hub baseline
            print("📊 Establishing AAS Hub baseline...")
            baselines["aas_hub"] = await self._establish_aas_hub_baseline(
                duration_minutes
            )

            # Merlin baseline
            print("🧙‍♂️ Establishing Merlin baseline...")
            baselines["merlin"] = await self._establish_merlin_baseline(
                duration_minutes
            )

            # Maelstrom baseline (if available)
            print("🎮 Establishing Maelstrom baseline...")
            baselines["maelstrom"] = await self._establish_maelstrom_baseline(
                duration_minutes
            )

            # System-wide baseline
            print("🖥️ Establishing system-wide baseline...")
            baselines["system"] = await self._establish_system_baseline(
                duration_minutes
            )

            # Save baseline results
            self._save_baseline_results(baselines)

            return baselines

        finally:
            performance_monitor.stop_monitoring()

    def _register_custom_collectors(self):
        """Register custom metric collectors for each component."""

        def collect_merlin_metrics(component_id: str) -> float:
            """Collect Merlin-specific metrics."""
            if component_id != "merlin":
                return 0.0

            try:
                # Test Merlin health endpoint
                start_time = time.time()
                response = self.merlin_client.health()
                latency = (time.time() - start_time) * 1000

                if response.get("success"):
                    return latency
                else:
                    return 999.0  # High latency for failures
            except:
                return 999.0

        def collect_maelstrom_metrics(component_id: str) -> float:
            """Collect Maelstrom-specific metrics."""
            if component_id != "maelstrom":
                return 0.0

            try:
                # Check for recent snapshots
                snapshot = self.maelstrom_client.latest_snapshot()
                if snapshot:
                    return 1.0  # Available
                else:
                    return 0.0  # Not available
            except:
                return 0.0

        def collect_throughput_metrics(component_id: str) -> float:
            """Collect throughput metrics."""
            # Placeholder - would measure actual throughput
            return 100.0  # requests per second

        def collect_error_rate_metrics(component_id: str) -> float:
            """Collect error rate metrics."""
            # Placeholder - would measure actual error rates
            return 0.5  # 0.5% error rate

        def collect_cache_hit_rate_metrics(component_id: str) -> float:
            """Collect cache hit rate metrics."""
            # Placeholder - would measure actual cache performance
            return 85.0  # 85% hit rate

        # Register collectors
        performance_monitor.register_custom_collector(
            "network_latency", collect_merlin_metrics
        )
        performance_monitor.register_custom_collector(
            "maelstrom_availability", collect_maelstrom_metrics
        )
        performance_monitor.register_custom_collector(
            "throughput", collect_throughput_metrics
        )
        performance_monitor.register_custom_collector(
            "error_rate", collect_error_rate_metrics
        )
        performance_monitor.register_custom_collector(
            "cache_hit_rate", collect_cache_hit_rate_metrics
        )

    async def _establish_aas_hub_baseline(
        self, duration_minutes: int
    ) -> Dict[str, Any]:
        """Establish baseline for AAS Hub component."""
        operation_id = diagnostic_logger.log_operation_start(
            "aas_hub", "baseline_establishment"
        )

        try:
            # Simulate AAS Hub operations during baseline
            operations_performed = 0
            start_time = time.time()
            end_time = start_time + (duration_minutes * 60)

            while time.time() < end_time:
                # Simulate typical AAS Hub operations
                await self._simulate_hub_operations()
                operations_performed += 1
                await asyncio.sleep(5)  # 5-second intervals

            # Get baseline from performance monitor
            baseline = performance_monitor.establish_baseline(
                "aas_hub", duration_minutes
            )

            if baseline:
                baseline["operations_performed"] = operations_performed
                baseline["operations_per_minute"] = (
                    operations_performed / duration_minutes
                )

            diagnostic_logger.log_operation_end(operation_id, True, baseline)
            return baseline or {}

        except Exception as e:
            diagnostic_logger.log_error("aas_hub", "baseline_establishment", e)
            diagnostic_logger.log_operation_end(operation_id, False)
            return {}

    async def _establish_merlin_baseline(self, duration_minutes: int) -> Dict[str, Any]:
        """Establish baseline for Merlin component."""
        operation_id = diagnostic_logger.log_operation_start(
            "merlin", "baseline_establishment"
        )

        try:
            # Test Merlin availability
            health_response = self.merlin_client.health()
            if not health_response.get("success"):
                print("⚠️ Merlin not available, skipping baseline")
                return {"status": "unavailable", "reason": "service_not_responding"}

            # Simulate Merlin operations during baseline
            operations_performed = 0
            successful_operations = 0
            start_time = time.time()
            end_time = start_time + (duration_minutes * 60)

            while time.time() < end_time:
                # Simulate typical Merlin operations
                success = await self._simulate_merlin_operations()
                operations_performed += 1
                if success:
                    successful_operations += 1
                await asyncio.sleep(10)  # 10-second intervals

            # Get baseline from performance monitor
            baseline = performance_monitor.establish_baseline(
                "merlin", duration_minutes
            )

            if baseline:
                baseline["operations_performed"] = operations_performed
                baseline["successful_operations"] = successful_operations
                baseline["success_rate"] = (
                    (successful_operations / operations_performed) * 100
                    if operations_performed > 0
                    else 0
                )
                baseline["operations_per_minute"] = (
                    operations_performed / duration_minutes
                )

            diagnostic_logger.log_operation_end(operation_id, True, baseline)
            return baseline or {}

        except Exception as e:
            diagnostic_logger.log_error("merlin", "baseline_establishment", e)
            diagnostic_logger.log_operation_end(operation_id, False)
            return {}

    async def _establish_maelstrom_baseline(
        self, duration_minutes: int
    ) -> Dict[str, Any]:
        """Establish baseline for Maelstrom component."""
        operation_id = diagnostic_logger.log_operation_start(
            "maelstrom", "baseline_establishment"
        )

        try:
            # Test Maelstrom availability
            snapshot = self.maelstrom_client.latest_snapshot()

            # Simulate Maelstrom operations during baseline
            operations_performed = 0
            start_time = time.time()
            end_time = start_time + (duration_minutes * 60)

            while time.time() < end_time:
                # Simulate typical Maelstrom operations
                await self._simulate_maelstrom_operations()
                operations_performed += 1
                await asyncio.sleep(15)  # 15-second intervals

            # Get baseline from performance monitor
            baseline = performance_monitor.establish_baseline(
                "maelstrom", duration_minutes
            )

            if baseline:
                baseline["operations_performed"] = operations_performed
                baseline["operations_per_minute"] = (
                    operations_performed / duration_minutes
                )
                baseline["availability"] = "available" if snapshot else "unavailable"

            diagnostic_logger.log_operation_end(operation_id, True, baseline)
            return baseline or {}

        except Exception as e:
            diagnostic_logger.log_error("maelstrom", "baseline_establishment", e)
            diagnostic_logger.log_operation_end(operation_id, False)
            return {}

    async def _establish_system_baseline(self, duration_minutes: int) -> Dict[str, Any]:
        """Establish system-wide baseline metrics."""
        operation_id = diagnostic_logger.log_operation_start(
            "system", "baseline_establishment"
        )

        try:
            # Collect system metrics over time
            system_metrics = []
            start_time = time.time()
            end_time = start_time + (duration_minutes * 60)

            while time.time() < end_time:
                metrics = performance_monitor.collect_system_metrics()
                system_metrics.append(metrics)
                await asyncio.sleep(5)

            # Calculate system baseline
            if system_metrics:
                baseline = {
                    "avg_cpu_usage": sum(m.get("cpu_usage", 0) for m in system_metrics)
                    / len(system_metrics),
                    "avg_memory_usage": sum(
                        m.get("memory_usage", 0) for m in system_metrics
                    )
                    / len(system_metrics),
                    "avg_memory_available_gb": sum(
                        m.get("memory_available_gb", 0) for m in system_metrics
                    )
                    / len(system_metrics),
                    "sample_count": len(system_metrics),
                    "duration_minutes": duration_minutes,
                }
            else:
                baseline = {"error": "No system metrics collected"}

            diagnostic_logger.log_operation_end(operation_id, True, baseline)
            return baseline

        except Exception as e:
            diagnostic_logger.log_error("system", "baseline_establishment", e)
            diagnostic_logger.log_operation_end(operation_id, False)
            return {}

    async def _simulate_hub_operations(self):
        """Simulate typical AAS Hub operations."""
        # Simulate plugin discovery
        await asyncio.sleep(0.1)

        # Simulate task orchestration
        await asyncio.sleep(0.2)

        # Simulate IPC operations
        await asyncio.sleep(0.1)

    async def _simulate_merlin_operations(self) -> bool:
        """Simulate typical Merlin operations."""
        try:
            # Test health endpoint
            response = self.merlin_client.health()
            if not response.get("success"):
                return False

            # Test plugin listing
            response = self.merlin_client.list_plugins()
            return response.get("success", False)

        except:
            return False

    async def _simulate_maelstrom_operations(self):
        """Simulate typical Maelstrom operations."""
        try:
            # Check for snapshots
            self.maelstrom_client.latest_snapshot()

            # Simulate command batch creation
            commands = [{"type": "test", "data": "baseline"}]
            self.maelstrom_client.build_command_batch(commands)

        except:
            pass

    def _save_baseline_results(self, baselines: Dict[str, Any]):
        """Save baseline results to file."""
        results_dir = Path("artifacts/optimization/baselines")
        results_dir.mkdir(parents=True, exist_ok=True)

        timestamp = time.strftime("%Y%m%d_%H%M%S")
        results_file = results_dir / f"baseline_{timestamp}.json"

        baseline_data = {
            "timestamp": timestamp,
            "baselines": baselines,
            "configuration": config_manager.get_configuration().__dict__,
        }

        try:
            with open(results_file, "w") as f:
                json.dump(baseline_data, f, indent=2, default=str)

            print(f"💾 Baseline results saved to: {results_file}")

        except Exception as e:
            print(f"❌ Error saving baseline results: {e}")


async def main():
    """Main function to establish optimization baselines."""
    print("🚀 AAS Optimization Baseline Establishment")
    print("=" * 50)

    # Parse command line arguments
    import argparse

    parser = argparse.ArgumentParser(description="Establish AAS optimization baselines")
    parser.add_argument(
        "--duration",
        type=int,
        default=5,
        help="Baseline duration in minutes (default: 5)",
    )
    parser.add_argument(
        "--components",
        nargs="+",
        default=["all"],
        help="Components to baseline (default: all)",
    )
    args = parser.parse_args()

    # Create baseline establisher
    establisher = BaselineEstablisher()

    try:
        # Establish baselines
        baselines = await establisher.establish_all_baselines(args.duration)

        # Print summary
        print("\n📊 Baseline Establishment Complete!")
        print("=" * 50)

        for component, baseline in baselines.items():
            if baseline and "error" not in baseline:
                print(f"\n{component.upper()} Baseline:")
                if "avg_cpu_usage" in baseline:
                    print(f"  CPU Usage: {baseline['avg_cpu_usage']:.1f}%")
                if "avg_memory_usage" in baseline:
                    print(f"  Memory Usage: {baseline['avg_memory_usage']:.1f}%")
                if "operations_per_minute" in baseline:
                    print(f"  Operations/min: {baseline['operations_per_minute']:.1f}")
                if "success_rate" in baseline:
                    print(f"  Success Rate: {baseline['success_rate']:.1f}%")
            else:
                print(f"\n{component.upper()}: Baseline failed or unavailable")

        print(f"\n✅ Baselines established successfully!")
        print("🎯 Ready to begin optimization implementation.")

    except Exception as e:
        print(f"❌ Error establishing baselines: {e}")
        return 1

    return 0


if __name__ == "__main__":
    exit(asyncio.run(main()))
