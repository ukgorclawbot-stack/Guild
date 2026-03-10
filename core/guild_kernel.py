from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.module_hive_runtime import ModuleKernel, VerificationResult
from core.manager_health_protocol import (
    LifecycleStateMixin,
    LifecycleState,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
)


class GuildAdapter(LifecycleStateMixin):  # type: ignore[misc]
    adapter_id: str = "adapter"
    display_name: str = "Guild Adapter"
    
    def __init__(self) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.RUNNING)

    def get_capabilities(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "guild.adapter.status",
                "description": "Report adapter status",
                "tags": ["guild", "adapter"],
            },
            {
                "name": "guild.tasks.read",
                "description": "Read guild tasks",
                "tags": ["guild", "tasks"],
            },
        ]

    def get_status(self) -> Dict[str, Any]:
        """Return GuildAdapter status with health protocol."""
        payload = (
            StatusPayloadBuilder("GuildAdapter")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_config("adapter_id", self.adapter_id)
            .with_config("display_name", self.display_name)
            .build()
        )
        # Preserve legacy keys
        payload.update({
            "adapter_id": self.adapter_id,
            "display_name": self.display_name,
        })
        return payload
    
    def health_check(self) -> HealthCheckResult:
        """Return standardized health check for GuildAdapter."""
        return HealthCheckResult(
            status=HealthStatus.HEALTHY,
            is_healthy=True,
            message="GuildAdapter operational"
        )

    def list_tasks(self) -> Dict[str, Any]:
        raise NotImplementedError

    def verify(self) -> VerificationResult:
        return VerificationResult(ok=True, issues=[], details=self.get_status())


class MarkdownGuildAdapter(GuildAdapter):
    adapter_id = "markdown_board"
    display_name = "Markdown Guild Board"

    def __init__(self, *, task_manager: Any = None, guild_manager: Any = None) -> None:
        super().__init__()
        self.task_manager = task_manager
        self.guild_manager = guild_manager

    def _board_path(self) -> Optional[Path]:
        if self.guild_manager and getattr(self.guild_manager, "task_board_path", None):
            return Path(self.guild_manager.task_board_path)
        return None

    def get_status(self) -> Dict[str, Any]:
        """Return MarkdownGuildAdapter status with health protocol."""
        path = self._board_path()
        exists = bool(path and path.exists())
        updated = None
        if exists:
            try:
                updated = datetime.fromtimestamp(
                    path.stat().st_mtime, tz=timezone.utc
                ).isoformat()
            except Exception:
                updated = None
        
        # Health based on board existence
        health_status = HealthStatus.HEALTHY if exists else HealthStatus.UNHEALTHY
        
        payload = (
            StatusPayloadBuilder("MarkdownGuildAdapter")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_config("adapter_id", self.adapter_id)
            .with_config("display_name", self.display_name)
            .with_config("board_path", str(path) if path else None)
            .with_metric("board_exists", exists)
            .build()
        )
        # Preserve legacy keys
        payload.update({
            "adapter_id": self.adapter_id,
            "display_name": self.display_name,
            "board_path": str(path) if path else None,
            "board_exists": exists,
            "last_updated": updated,
        })
        return payload
    
    def health_check(self) -> HealthCheckResult:
        """Return standardized health check for MarkdownGuildAdapter."""
        path = self._board_path()
        board_exists = bool(path and path.exists())
        is_healthy = board_exists
        
        return (
            HealthCheckResult(
                status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
                is_healthy=is_healthy,
                message="MarkdownGuildAdapter operational" if is_healthy else "Board file missing"
            )
            .add_check("board_exists", board_exists)
        )

    def list_tasks(self) -> Dict[str, Any]:
        if self.task_manager is not None:
            return self.task_manager.get_all_tasks()
        if not self.guild_manager:
            return {"tasks": [], "total": 0}
        _, tasks, _ = self.guild_manager.parse_board()
        return {"tasks": tasks, "total": len(tasks)}

    def get_capabilities(self) -> List[Dict[str, Any]]:
        return super().get_capabilities() + [
            {
                "name": "guild.adapter.markdown",
                "description": "Markdown guild board adapter",
                "tags": ["guild", "adapter", "markdown"],
            }
        ]

    def verify(self) -> VerificationResult:
        status = self.get_status()
        issues: List[str] = []
        if not status.get("board_exists"):
            issues.append("board_missing")
        return VerificationResult(ok=len(issues) == 0, issues=issues, details=status)


class LinearGuildAdapter(GuildAdapter):
    adapter_id = "linear"
    display_name = "Linear Board"

    def __init__(self, *, config: Any = None) -> None:
        super().__init__()
        self.config = config

    def _configured(self) -> bool:
        return bool(
            self.config
            and getattr(self.config, "linear_api_key", None)
            and getattr(self.config, "linear_team_id", None)
        )

    def get_status(self) -> Dict[str, Any]:
        """Return LinearGuildAdapter status with health protocol."""
        configured = self._configured()
        team_id = getattr(self.config, "linear_team_id", None) if self.config else None
        
        # Health based on configuration status
        health_status = HealthStatus.HEALTHY if configured else HealthStatus.DEGRADED
        
        payload = (
            StatusPayloadBuilder("LinearGuildAdapter")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_config("adapter_id", self.adapter_id)
            .with_config("display_name", self.display_name)
            .with_config("team_id", team_id)
            .with_metric("configured", configured)
            .build()
        )
        # Preserve legacy keys
        payload.update({
            "adapter_id": self.adapter_id,
            "display_name": self.display_name,
            "configured": configured,
            "team_id": team_id,
        })
        return payload
    
    def health_check(self) -> HealthCheckResult:
        """Return standardized health check for LinearGuildAdapter."""
        configured = self._configured()
        is_healthy = configured
        
        return (
            HealthCheckResult(
                status=HealthStatus.HEALTHY if is_healthy else HealthStatus.DEGRADED,
                is_healthy=is_healthy,
                message="LinearGuildAdapter operational" if is_healthy else "Linear not configured"
            )
            .add_check("configured", configured)
        )

    def list_tasks(self) -> Dict[str, Any]:
        if not self._configured():
            return {"tasks": [], "total": 0, "source": "linear"}
        try:
            from core.adapter_linear import LinearSync

            sync = LinearSync(self.config.linear_api_key)
            tasks = sync.get_active_tasks(self.config.linear_team_id)
            mapped = []
            for item in tasks:
                mapped.append(
                    {
                        "id": item.get("id"),
                        "title": item.get("title"),
                        "status": (item.get("status") or {}).get("name"),
                        "source": "linear",
                    }
                )
            return {"tasks": mapped, "total": len(mapped), "source": "linear"}
        except Exception as exc:
            logger.warning(f"Linear adapter failed to list tasks: {exc}")
            return {"tasks": [], "total": 0, "source": "linear"}

    def get_capabilities(self) -> List[Dict[str, Any]]:
        return super().get_capabilities() + [
            {
                "name": "guild.adapter.linear",
                "description": "Linear guild board adapter",
                "tags": ["guild", "adapter", "linear"],
            }
        ]

    def verify(self) -> VerificationResult:
        return VerificationResult(ok=True, issues=[], details=self.get_status())


@dataclass
class GuildKernel(ModuleKernel):
    hub: Any
    manifest: Optional[Any] = None
    module_id: str = "guild"
    display_name: str = "Guild"
    adapters: List[GuildAdapter] = field(default_factory=list)
    primary_adapter_id: Optional[str] = None
    plugin_paths: List[Path] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.plugin_paths = self._resolve_plugin_paths()

    def _resolve_plugin_paths(self) -> List[Path]:
        root_obj = getattr(self.manifest, "root", None)
        root = root_obj if isinstance(root_obj, Path) else Path.cwd()
        plugin_config = getattr(self.manifest, "plugins", {}) or {}
        configured = plugin_config.get("paths") or []
        if not configured:
            guild_plugins = root / "guild" / "plugins"
            configured = ["guild/plugins"] if guild_plugins.exists() else ["plugins"]

        resolved: List[Path] = []
        for entry in configured:
            if not isinstance(entry, str) or not entry.strip():
                continue
            candidate = Path(entry.strip())
            if not candidate.is_absolute():
                candidate = root / candidate
            resolved.append(candidate)
        return resolved

    def _list_plugins(self) -> List[str]:
        entries: List[str] = []
        for root in self.plugin_paths:
            if not root.exists():
                continue
            try:
                for item in root.iterdir():
                    if item.name.startswith("."):
                        continue
                    if item.is_dir():
                        entries.append(item.name)
                    elif item.is_file() and item.suffix == ".py":
                        entries.append(item.stem)
            except Exception:
                continue
        return sorted(set(entries))

    def register_adapter(self, adapter: GuildAdapter, *, primary: bool = False) -> None:
        if adapter is None:
            return
        self.adapters.append(adapter)
        if primary or self.primary_adapter_id is None:
            self.primary_adapter_id = adapter.adapter_id

    def primary_adapter(self) -> Optional[GuildAdapter]:
        if not self.adapters:
            return None
        if self.primary_adapter_id is None:
            return self.adapters[0]
        for adapter in self.adapters:
            if adapter.adapter_id == self.primary_adapter_id:
                return adapter
        return self.adapters[0]

    def capabilities(self) -> List[str]:
        return [
            "guild.kernel.health",
            "guild.kernel.verify",
            "guild.plugins.list",
            "guild.tasks.read",
            "guild.tasks.start",
            "guild.tasks.complete",
        ]

    def get_capabilities(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "guild.kernel.health",
                "description": "Guild kernel health",
                "tags": ["guild", "kernel"],
            },
            {
                "name": "guild.kernel.verify",
                "description": "Guild kernel verification",
                "tags": ["guild", "kernel"],
            },
            {
                "name": "guild.plugins.list",
                "description": "List guild module plugins",
                "tags": ["guild", "plugins"],
            },
            {
                "name": "guild.tasks.read",
                "description": "Read guild tasks",
                "tags": ["guild", "tasks"],
            },
            {
                "name": "guild.tasks.start",
                "description": "Start guild task",
                "tags": ["guild", "tasks"],
            },
            {
                "name": "guild.tasks.complete",
                "description": "Complete guild task",
                "tags": ["guild", "tasks"],
            },
        ]

    def list_tasks(self) -> Dict[str, Any]:
        adapter = self.primary_adapter()
        if adapter is not None:
            return adapter.list_tasks()
        if hasattr(self.hub, "tasks"):
            return self.hub.tasks.get_all_tasks()
        return {"tasks": [], "total": 0}

    def health(self) -> Dict[str, Any]:
        adapter = self.primary_adapter()
        adapter_status = adapter.get_status() if adapter else None
        plugins = self._list_plugins()
        payload: Dict[str, Any] = {
            "module": self.module_id,
            "adapter": adapter_status,
            "plugin_paths": [str(path) for path in self.plugin_paths],
            "plugin_count": len(plugins),
            "plugins": plugins,
        }
        try:
            tasks_payload = self.list_tasks()
            payload["task_total"] = tasks_payload.get("total")
            payload["status_counts"] = tasks_payload.get("status_counts", {})
        except Exception as exc:
            logger.debug(f"Guild kernel failed to load tasks: {exc}")
        return payload

    def verify(self) -> VerificationResult:
        issues: List[str] = []
        details: Dict[str, Any] = {
            "plugin_paths": [str(path) for path in self.plugin_paths],
        }

        adapter = self.primary_adapter()
        if adapter is None:
            issues.append("adapter_missing")
        else:
            adapter_result = adapter.verify()
            issues.extend(adapter_result.issues)
            details["adapter"] = adapter_result.details

        missing = [str(path) for path in self.plugin_paths if not path.exists()]
        if missing:
            issues.append("plugin_paths_missing")
        details["missing_plugin_paths"] = missing

        return VerificationResult(
            ok=len(issues) == 0,
            issues=sorted(set(issues)),
            details=details,
        )

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        adapter = self.primary_adapter()
        return {
            "ok": False,
            "reason": reason,
            "attempt": attempt,
            "adapter": adapter.adapter_id if adapter else None,
        }

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        if capability == "guild.kernel.health":
            return self.health()
        if capability == "guild.kernel.verify":
            result = self.verify()
            return {
                "ok": result.ok,
                "issues": result.issues,
                "details": result.details,
            }
        if capability == "guild.plugins.list":
            return {
                "ok": True,
                "plugin_paths": [str(path) for path in self.plugin_paths],
                "plugins": self._list_plugins(),
            }
        if capability == "guild.tasks.read":
            return self.list_tasks()
        if capability == "guild.tasks.start":
            task_id = args.get("task_id")
            actor = args.get("actor_name") or args.get("assignee") or "System"
            if hasattr(self.hub, "tasks"):
                return self.hub.tasks.claim_task(
                    task_id=task_id, actor_name=actor
                )
            return {"ok": False, "error": "task_manager_unavailable"}
        if capability == "guild.tasks.complete":
            task_id = args.get("task_id")
            if not task_id:
                return {"ok": False, "error": "task_id_required"}
            metrics = args.get("metrics")
            if hasattr(self.hub, "tasks"):
                ok = self.hub.tasks.complete_task(task_id, metrics=metrics)
                return {"ok": bool(ok), "task_id": task_id}
            return {"ok": False, "error": "task_manager_unavailable"}
        raise RuntimeError(f"Unsupported capability for guild: {capability}")
