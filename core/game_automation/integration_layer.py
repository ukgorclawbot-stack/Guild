"""Integration layer for game automation and AAS optimization primitives."""

from __future__ import annotations

from typing import Any, Dict, List

try:
    from core.optimization.async_orchestrator import async_orchestrator
    from core.optimization.batch_processor import batch_processor
    from core.optimization.intelligence_cache import intelligence_cache
    from core.optimization.performance_monitor import performance_monitor
except Exception:  # pragma: no cover - optional optimization dependencies
    async_orchestrator = None
    batch_processor = None
    intelligence_cache = None
    performance_monitor = None


class _NullPerformanceMonitor:
    def register_component(self, *_args: Any, **_kwargs: Any) -> None:
        return None

    def register_custom_collector(self, *_args: Any, **_kwargs: Any) -> None:
        return None


class IntegrationLayer:
    """Integration layer scaffold that exposes AAS optimization primitives."""

    def __init__(self) -> None:
        self.intelligence_cache = intelligence_cache
        self.async_orchestrator = async_orchestrator
        self.batch_processor = batch_processor
        self.performance_monitor = performance_monitor or _NullPerformanceMonitor()

    def register_component(
        self, component_id: str, metadata: Dict[str, Any] | None = None
    ) -> None:
        self.performance_monitor.register_component(component_id, metadata or {})

    def record_metric(self, component_id: str, metric_name: str, value: float) -> None:
        def collector(_component_id: str) -> float:
            return value

        self.performance_monitor.register_custom_collector(metric_name, collector)

    def get_game_interface(self, game_type: str) -> Dict[str, Any]:
        return {
            "game_type": game_type,
            "api_version": "1.0",
            "actions": ["start", "stop", "pause"],
        }

    def distribute_workload(self, instances: int, tasks: List[str]) -> List[List[str]]:
        if instances <= 0:
            instances = 1
        buckets: List[List[str]] = [[] for _ in range(instances)]
        for idx, task in enumerate(tasks):
            buckets[idx % instances].append(task)
        return buckets

    def deployment_spec(self, replicas: int, image: str = "gam") -> Dict[str, Any]:
        return {"replicas": max(1, replicas), "image": image, "kind": "Deployment"}

    def onboard_game(
        self, game_id: str, config: Dict[str, Any] | None = None
    ) -> Dict[str, Any]:
        return {
            "game_id": game_id,
            "status": "ready",
            "config": config or {},
            "api_version": "1.0",
        }

    def is_backward_compatible(self, version: str, current: str = "1.0") -> bool:
        def _parse(value: str) -> tuple[int, ...]:
            return tuple(int(part) for part in value.split(".") if part.isdigit())

        return _parse(version) <= _parse(current)
