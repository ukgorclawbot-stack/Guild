"""
Observability Plugin - exposes metrics snapshots and history.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class ObservabilityState:
    initialized: bool = False


class ObservabilityPlugin:
    id = "observability"
    version = "0.1.0"
    capabilities = [
        "obs.metrics.current",
        "obs.metrics.history",
        "obs.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.state = ObservabilityState()

    def commands(self) -> Dict[str, Any]:
        return {
            "obs.metrics.current": self.metrics_current,
            "obs.metrics.history": self.metrics_history,
            "obs.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {"ok": True, "plugin": self.id, "initialized": self.state.initialized}

    def metrics_current(self) -> Dict[str, Any]:
        monitor = _get_performance_monitor()
        if monitor is None:
            return {"ok": False, "error": "performance monitor unavailable"}
        data = {}
        for component_id in monitor.metrics_history.keys():
            latest = monitor.get_latest_metrics(component_id)
            if latest:
                data[component_id] = _metric_to_dict(latest)
        self.state.initialized = True
        return {"ok": True, "metrics": data}

    def metrics_history(self, component_id: str, hours: int = 1) -> Dict[str, Any]:
        monitor = _get_performance_monitor()
        if monitor is None:
            return {"ok": False, "error": "performance monitor unavailable"}
        if not component_id:
            return {"ok": False, "error": "component_id is required"}
        history = monitor.get_metrics_history(component_id, hours=hours)
        payload = [_metric_to_dict(m) for m in history]
        self.state.initialized = True
        return {"ok": True, "metrics": payload, "count": len(payload)}


def _get_performance_monitor():
    try:
        from core.optimization.performance_monitor import PerformanceMonitor

        return PerformanceMonitor()
    except Exception:
        return None


def _metric_to_dict(metric: Any) -> Dict[str, Any]:
    if hasattr(metric, "to_dict"):
        return metric.to_dict()
    try:
        from dataclasses import asdict

        return asdict(metric)
    except Exception:
        return {"value": metric}


def register(hub: Optional[Any] = None) -> ObservabilityPlugin:
    return ObservabilityPlugin(hub)
