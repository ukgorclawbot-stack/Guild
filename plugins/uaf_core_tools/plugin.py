"""Expose selected UAF capabilities as reusable Guild tools."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from core.uaf_tools import execute_workflow_dag, extract_incident_patterns


class UAFToolsPlugin:
    id = "uaf_core_tools"
    version = "0.1.0"
    capabilities = [
        "uaf.workflow.execute_dag",
        "uaf.patterns.extract",
        "uaf.tools.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    def commands(self) -> Dict[str, Any]:
        return {
            "uaf.workflow.execute_dag": self.workflow_execute_dag,
            "uaf.patterns.extract": self.patterns_extract,
            "uaf.tools.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {
            "ok": True,
            "plugin": self.id,
            "version": self.version,
        }

    def workflow_execute_dag(self, request: Dict[str, Any]) -> Dict[str, Any]:
        tasks = list(request.get("tasks") or [])
        config = request.get("config") or {}
        orchestrator = self._resolve_hub_orchestrator()
        return execute_workflow_dag(
            tasks,
            config=config if isinstance(config, dict) else {},
            orchestrator=orchestrator,
        )

    def patterns_extract(self, request: Dict[str, Any]) -> Dict[str, Any]:
        events = list(request.get("events") or [])
        return extract_incident_patterns(events)

    def _resolve_hub_orchestrator(self) -> Any | None:
        if self.hub is None:
            return None
        for attr in ("orchestrator", "_orchestrator", "unified_orchestrator", "_unified_orchestrator"):
            value = getattr(self.hub, attr, None)
            if value is not None:
                return value
        return None


def register(hub: Optional[Any] = None) -> UAFToolsPlugin:
    return UAFToolsPlugin(hub)
