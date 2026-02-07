"""Optimization system integrator for cross-component wiring."""

from __future__ import annotations

from typing import Any, Dict, List

from core.optimization.alert_manager import AlertManager
from core.optimization.auto_scaler import AutoScaler
from core.optimization.load_balancer import LoadBalancer
from core.optimization.migration_manager import OptimizationMigrationManager
from core.optimization.performance_monitor import performance_monitor
from core.optimization.security_manager import OptimizationSecurityManager


class OptimizationIntegrator:
    """Wire optimization components and expose integration helpers."""

    def __init__(self) -> None:
        self.performance_monitor = performance_monitor
        self.load_balancer = LoadBalancer()
        self.auto_scaler = AutoScaler()
        self.alert_manager = AlertManager()
        self.security_manager = OptimizationSecurityManager()
        self.migration_manager = OptimizationMigrationManager()

    def feature_parity_preserved(self, previous: List[str], current: List[str]) -> bool:
        return set(previous).issubset(set(current))

    def resource_usage_snapshot(self, component_id: str) -> Dict[str, Any]:
        if component_id not in self.performance_monitor.components:
            self.performance_monitor.register_component(component_id)
        metrics = self.performance_monitor.collect_component_metrics(component_id)
        return {
            "component_id": component_id,
            "cpu_usage": metrics.cpu_usage,
            "memory_usage": metrics.memory_usage,
        }

    def latency_improvement(self, before_ms: float, after_ms: float) -> float:
        return before_ms - after_ms

    def run_validation(self, component_id: str) -> Dict[str, Any]:
        if component_id not in self.performance_monitor.components:
            self.performance_monitor.register_component(component_id)
        metrics = self.performance_monitor.collect_component_metrics(component_id)
        alerts = self.alert_manager.evaluate({"error_rate": metrics.error_rate})
        return {
            "component_id": component_id,
            "alerts": alerts,
            "metrics_collected": True,
        }
