"""Shared automation service layer for CLI and plugin entrypoints."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any, Callable

from core.plugin_manifest import load_manifest_report
from core.plugin_registry import get_plugin_registry


def _serialize(value: Any) -> Any:
    if hasattr(value, "as_dict") and callable(value.as_dict):
        return value.as_dict()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: _serialize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    if isinstance(value, tuple):
        return [_serialize(item) for item in value]
    if hasattr(value, "__dict__"):
        return {
            key: _serialize(item)
            for key, item in vars(value).items()
            if not key.startswith("_")
        }
    return value


def _normalize_plugins(registry: Any) -> list[Any]:
    if registry is None:
        return []
    if hasattr(registry, "iter_registered") and callable(registry.iter_registered):
        normalized: list[Any] = []
        for item in registry.iter_registered():
            if isinstance(item, tuple) and len(item) == 2:
                normalized.append(item[1])
            else:
                normalized.append(item)
        return normalized
    return list(registry)


class CLIAutomationService:
    def __init__(
        self,
        integration_engine: Any,
        *,
        plugin_registry_loader: Callable[[], list[Any]] = get_plugin_registry,
        manifest_report_loader: Callable[[Path], tuple[Any, list[str], list[str]]] = load_manifest_report,
    ) -> None:
        self.integration_engine = integration_engine
        self.plugin_registry_loader = plugin_registry_loader
        self.manifest_report_loader = manifest_report_loader

    async def run_pipeline(self, goal: str, **kwargs: Any) -> dict[str, Any]:
        result = await self.integration_engine.run_pipeline(goal, **kwargs)
        return _serialize(result)

    async def batch_quest(
        self,
        quest_id: str,
        *,
        include_non_queued: bool = False,
        dry_run: bool = False,
        max_tasks: int | None = None,
    ) -> dict[str, Any]:
        result = await self.integration_engine.batch_quest(
            quest_id,
            include_non_queued=include_non_queued,
            dry_run=dry_run,
            max_tasks=max_tasks,
        )
        return _serialize(result)

    async def resume_pipeline(self, run_id: str, *, force: bool = False) -> dict[str, Any] | None:
        result = await self.integration_engine.resume_pipeline(run_id, force=force)
        return None if result is None else _serialize(result)

    def validate_plugins(self, plugin_name: str | None = None) -> dict[str, Any]:
        plugins = _normalize_plugins(self.plugin_registry_loader())
        if plugin_name:
            plugins = [plugin for plugin in plugins if plugin.name == plugin_name]

        results: list[dict[str, Any]] = []
        for meta in plugins:
            manifest, errors, warnings = self.manifest_report_loader(Path(meta.path))
            if not manifest:
                results.append(
                    {
                        "name": meta.name,
                        "status": "missing_manifest",
                        "errors": [],
                        "warnings": [],
                    }
                )
                continue

            results.append(
                {
                    "name": meta.name,
                    "status": "invalid" if errors else "valid",
                    "errors": list(errors),
                    "warnings": list(warnings),
                    "manifest": manifest,
                    "capability_count": len(manifest.get("capabilities", [])),
                }
            )

        return {
            "count": len(results),
            "plugins": results,
        }
