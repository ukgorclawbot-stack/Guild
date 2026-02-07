#!/usr/bin/env python3
"""
Setup script for optimization dashboard integration.

This script initializes the optimization infrastructure and registers
components for monitoring to enable the dashboard functionality.
"""

import asyncio
import time
from pathlib import Path
import sys

# Add the project root to the path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.optimization import performance_monitor, config_manager, diagnostic_logger


def setup_optimization_infrastructure():
    """Initialize optimization infrastructure for dashboard integration."""

    print("Setting up optimization infrastructure for dashboard...")

    # Register core components for monitoring
    components_to_register = [
        ("aas_hub", {"type": "orchestrator", "description": "Main AAS Hub"}),
        ("merlin", {"type": "ai_service", "description": "AI Assistant Service"}),
        ("maelstrom", {"type": "game_client", "description": "Game Automation Client"}),
        ("web_server", {"type": "api_server", "description": "Web API Server"}),
        ("dashboard", {"type": "ui_client", "description": "Dashboard UI"}),
    ]

    for component_id, metadata in components_to_register:
        performance_monitor.register_component(component_id, metadata)
        print(f"Registered component: {component_id}")

    # Register custom metric collectors
    def get_api_latency(component_id: str) -> float:
        """Mock API latency collector."""
        import random

        return random.uniform(1.0, 50.0)  # Mock latency between 1-50ms

    def get_throughput(component_id: str) -> float:
        """Mock throughput collector."""
        import random

        return random.uniform(10.0, 100.0)  # Mock throughput 10-100 ops/sec

    def get_error_rate(component_id: str) -> float:
        """Mock error rate collector."""
        import random

        return random.uniform(0.0, 5.0)  # Mock error rate 0-5%

    def get_cache_hit_rate(component_id: str) -> float:
        """Mock cache hit rate collector."""
        import random

        return random.uniform(70.0, 95.0)  # Mock cache hit rate 70-95%

    performance_monitor.register_custom_collector("network_latency", get_api_latency)
    performance_monitor.register_custom_collector("throughput", get_throughput)
    performance_monitor.register_custom_collector("error_rate", get_error_rate)
    performance_monitor.register_custom_collector("cache_hit_rate", get_cache_hit_rate)

    print("Registered custom metric collectors")

    # Set performance thresholds
    default_thresholds = {
        "cpu_usage": 80.0,
        "memory_usage": 85.0,
        "network_latency": 100.0,
        "error_rate": 5.0,
    }

    for component_id, _ in components_to_register:
        performance_monitor.set_performance_thresholds(component_id, default_thresholds)
        print(f"Set thresholds for: {component_id}")

    # Start performance monitoring
    if not performance_monitor.is_monitoring:
        performance_monitor.start_monitoring()
        print("Started performance monitoring")
    else:
        print("Performance monitoring already active")

    # Log initialization event
    diagnostic_logger.log_event(
        level="INFO",
        component="setup_script",
        message="Optimization infrastructure initialized for dashboard",
        metadata={
            "registered_components": len(components_to_register),
            "monitoring_active": performance_monitor.is_monitoring,
            "config_loaded": config_manager.get_current_config() is not None,
        },
    )

    print("Optimization infrastructure setup complete!")

    # Collect some initial metrics
    print("Collecting initial metrics...")
    for component_id, _ in components_to_register:
        metrics = performance_monitor.collect_component_metrics(component_id)
        print(
            f"  {component_id}: CPU={metrics.cpu_usage:.1f}%, Memory={metrics.memory_usage:.1f}%, Latency={metrics.network_latency:.1f}ms"
        )

    return True


def establish_baselines():
    """Establish performance baselines for registered components."""
    print("\nEstablishing performance baselines (this may take a few minutes)...")

    components = list(performance_monitor.components.keys())

    for component_id in components:
        print(f"Establishing baseline for {component_id}...")
        baseline = performance_monitor.establish_baseline(
            component_id, duration_minutes=1
        )  # Short duration for demo
        if baseline:
            print(
                f"  Baseline established: CPU={baseline['cpu_usage']:.1f}%, Memory={baseline['memory_usage']:.1f}%"
            )
        else:
            print(f"  Failed to establish baseline for {component_id}")

    print("Baseline establishment complete!")


def main():
    """Main setup function."""
    try:
        # Setup infrastructure
        setup_optimization_infrastructure()

        # Wait a moment for metrics collection
        print("\nWaiting for initial metrics collection...")
        time.sleep(10)

        # Establish baselines
        establish_baselines()

        print("\n" + "=" * 60)
        print("OPTIMIZATION DASHBOARD SETUP COMPLETE")
        print("=" * 60)
        print("The dashboard optimization tab should now show:")
        print("- Real-time performance metrics")
        print("- Performance improvements vs baseline")
        print("- System status and configuration")
        print("- Recent optimization events")
        print("\nYou can now access the optimization dashboard at:")
        print("http://localhost:5173 (if running in dev mode)")
        print("Navigate to the 'Optimization' tab to see the data.")

    except Exception as e:
        print(f"Error during setup: {e}")
        import traceback

        traceback.print_exc()
        return False

    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
