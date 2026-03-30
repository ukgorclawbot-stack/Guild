"""Expose CLI automation services as Guild plugin capabilities."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from core.cli_automation_service import CLIAutomationService
from core.plugin_manifest import load_manifest_report
from core.plugin_registry import get_plugin_registry


class CLIAutomationServicesPlugin:
    id = "cli_automation_services"
    version = "0.1.0"
    capabilities = [
        "automation.run_pipeline",
        "automation.batch_quest",
        "automation.resume_pipeline",
        "plugins.validate",
        "automation.tools.health",
    ]

    def __init__(
        self,
        hub: Any | None = None,
        *,
        plugin_registry_loader: Callable[[], list[Any]] = get_plugin_registry,
        manifest_report_loader: Callable[[Path], tuple[Any, list[str], list[str]]] = load_manifest_report,
    ) -> None:
        self.hub = hub
        self.plugin_registry_loader = plugin_registry_loader
        self.manifest_report_loader = manifest_report_loader

    def commands(self) -> dict[str, Any]:
        return {
            "automation.run_pipeline": self.run_pipeline,
            "automation.batch_quest": self.batch_quest,
            "automation.resume_pipeline": self.resume_pipeline,
            "plugins.validate": self.validate_plugins,
            "automation.tools.health": self.health,
        }

    def health(self) -> dict[str, Any]:
        return {"ok": True, "plugin": self.id, "version": self.version}

    def _service(self) -> CLIAutomationService:
        integration_engine = getattr(self.hub, "integration_engine", None)
        if integration_engine is None:
            raise RuntimeError("hub.integration_engine is required")
        return CLIAutomationService(
            integration_engine,
            plugin_registry_loader=self.plugin_registry_loader,
            manifest_report_loader=self.manifest_report_loader,
        )

    async def run_pipeline(self, request: dict[str, Any]) -> dict[str, Any]:
        goal = str(request.get("goal") or "").strip()
        if not goal:
            return {"error": "goal is required"}
        return await self._service().run_pipeline(
            goal,
            priority=str(request.get("priority") or "medium"),
            task_type=str(request.get("task_type") or "feature"),
            batch=bool(request.get("batch", True)),
            wait_for_batch=bool(request.get("wait_for_batch", False)),
            propose=bool(request.get("propose", False)),
            implement=bool(request.get("implement", False)),
            poll_interval_s=float(request.get("poll_interval", 300.0)),
            timeout_s=float(request.get("timeout", 3600.0)),
        )

    async def batch_quest(self, request: dict[str, Any]) -> dict[str, Any]:
        return await self._service().batch_quest(
            str(request.get("quest_id") or ""),
            include_non_queued=bool(request.get("include_non_queued", False)),
            dry_run=bool(request.get("dry_run", False)),
            max_tasks=request.get("max_tasks"),
        )

    async def resume_pipeline(self, request: dict[str, Any]) -> dict[str, Any]:
        run_id = str(request.get("run_id") or "").strip()
        if not run_id:
            return {"error": "run_id is required"}
        result = await self._service().resume_pipeline(
            run_id,
            force=bool(request.get("force", False)),
        )
        return result or {"error": f"Pipeline run not found: {run_id}"}

    def validate_plugins(self, request: dict[str, Any]) -> dict[str, Any]:
        plugin_name = request.get("plugin_name")
        return self._service().validate_plugins(
            str(plugin_name) if plugin_name is not None else None
        )


def register(
    hub: Any | None = None,
    *,
    plugin_registry_loader: Callable[[], list[Any]] = get_plugin_registry,
    manifest_report_loader: Callable[[Path], tuple[Any, list[str], list[str]]] = load_manifest_report,
) -> CLIAutomationServicesPlugin:
    return CLIAutomationServicesPlugin(
        hub,
        plugin_registry_loader=plugin_registry_loader,
        manifest_report_loader=manifest_report_loader,
    )
