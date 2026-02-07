"""Optimization savings report generator."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.optimization.config_manager import config_manager
from core.optimization.performance_monitor import performance_monitor

try:
    from core.optimization.connection_pool import connection_pool_manager
except Exception:  # pragma: no cover
    connection_pool_manager = None

try:
    from core.optimization.intelligence_cache import intelligence_cache
except Exception:  # pragma: no cover
    intelligence_cache = None

try:
    from core.optimization.plugin_consolidation import PluginConsolidationManager
except Exception:  # pragma: no cover
    PluginConsolidationManager = None

try:
    from core.optimization.llm_backend_manager import llm_backend_manager
except Exception:  # pragma: no cover
    llm_backend_manager = None


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _improvement(metric: str, before: float, after: float) -> float:
    if metric in {"throughput", "cache_hit_rate"}:
        return after - before
    return before - after


class OptimizationSavingsReporter:
    """Generate savings report across optimization components."""

    def __init__(self, output_path: str = "artifacts/optimization/savings_report.json"):
        self.output_path = Path(output_path)

    def _component_ids(self, requested: Optional[List[str]]) -> List[str]:
        if requested:
            return requested
        ids = list(performance_monitor.components.keys())
        if performance_monitor.baselines:
            ids.extend(list(performance_monitor.baselines.keys()))
        return sorted(set(ids))

    def _collect_component_report(self, component_id: str) -> Dict[str, Any]:
        baseline = performance_monitor.baselines.get(component_id, {})
        current = performance_monitor.collect_component_metrics(component_id)
        current_dict = {
            "cpu_usage": current.cpu_usage,
            "memory_usage": current.memory_usage,
            "network_latency": current.network_latency,
            "throughput": current.throughput,
            "error_rate": current.error_rate,
            "cache_hit_rate": current.cache_hit_rate,
        }
        improvements = {}
        for key, value in current_dict.items():
            before = float(baseline.get(key, value))
            improvements[key] = _improvement(key, before, value)
        return {
            "baseline": baseline,
            "current": current_dict,
            "improvements": improvements,
        }

    def build_report(self, component_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        component_ids = self._component_ids(component_ids)
        components = {
            component_id: self._collect_component_report(component_id)
            for component_id in component_ids
        }

        pools = (
            connection_pool_manager.get_pool_statistics()
            if connection_pool_manager is not None
            else {}
        )
        cache_stats = (
            asdict(intelligence_cache.stats)
            if intelligence_cache is not None
            else {}
        )
        consolidation = (
            PluginConsolidationManager().generate_consolidation_report()
            if PluginConsolidationManager is not None
            else {}
        )
        llm_status = (
            llm_backend_manager.get_backend_status()
            if llm_backend_manager is not None
            else {}
        )
        config_snapshot = asdict(config_manager.get_configuration())

        report = {
            "generated_at": _utcnow(),
            "components": components,
            "connection_pools": pools,
            "cache": cache_stats,
            "consolidation": consolidation,
            "llm_backends": llm_status,
            "configuration": config_snapshot,
        }
        return report

    def save_report(self, report: Dict[str, Any]) -> str:
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return str(self.output_path)
