"""
Scheduler Plugin - wraps PluginRuntime scheduling utilities.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class SchedulerState:
    initialized: bool = False


class SchedulerPlugin:
    id = "scheduler"
    version = "0.1.0"
    capabilities = [
        "schedule.create",
        "schedule.list",
        "schedule.remove",
        "schedule.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.state = SchedulerState()

    def commands(self) -> Dict[str, Any]:
        return {
            "schedule.create": self.create_job,
            "schedule.list": self.list_jobs,
            "schedule.remove": self.remove_job,
            "schedule.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {"ok": True, "plugin": self.id, "initialized": self.state.initialized}

    def list_jobs(self) -> Dict[str, Any]:
        runtime = self._get_runtime()
        if runtime is None:
            return {"ok": False, "error": "plugin runtime unavailable"}
        schedule = runtime._load_schedule()
        return {"ok": True, "jobs": schedule, "count": len(schedule)}

    def create_job(
        self,
        plugin_id: str,
        command: str,
        schedule: str,
        enabled: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        runtime = self._get_runtime()
        if runtime is None:
            return {"ok": False, "error": "plugin runtime unavailable"}
        if not plugin_id or not command or not schedule:
            return {"ok": False, "error": "plugin_id, command, schedule are required"}
        entry = {
            "plugin_id": plugin_id,
            "command": command,
            "schedule": schedule,
            "enabled": bool(enabled),
            "metadata": metadata or {},
        }
        runtime.add_scheduled_job(entry)
        self.state.initialized = True
        return {"ok": True, "job": entry}

    def remove_job(self, plugin_id: str, command: str) -> Dict[str, Any]:
        runtime = self._get_runtime()
        if runtime is None:
            return {"ok": False, "error": "plugin runtime unavailable"}
        schedule = runtime._load_schedule()
        new_schedule = [
            entry
            for entry in schedule
            if not (
                entry.get("plugin_id") == plugin_id
                and entry.get("command") == command
            )
        ]
        runtime._save_schedule(new_schedule)
        self.state.initialized = True
        return {"ok": True, "removed": len(schedule) - len(new_schedule)}

    def _get_runtime(self):
        if not self.hub:
            return None
        return getattr(self.hub, "plugin_runtime", None)


def register(hub: Optional[Any] = None) -> SchedulerPlugin:
    return SchedulerPlugin(hub)

