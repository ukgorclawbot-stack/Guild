from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import importlib.util
import json
import os
import sys
import time

from loguru import logger

from core.module_hive_runtime import ModuleKernel, VerificationResult


@dataclass
class HubKernel(ModuleKernel):
    hub: Any
    manifest: Any

    module_id: str = "hub-core"
    display_name: str = "Hub Core"

    def capabilities(self) -> List[str]:
        return [
            "core.health",
            "core.status",
            "core.hives.status",
            "core.events",
            "core.repairs",
        ]

    def health(self) -> Dict[str, Any]:
        try:
            return self.hub.get_health_summary_cached()
        except Exception as exc:
            return {"status": "unknown", "error": str(exc)}

    def verify(self) -> VerificationResult:
        issues: List[str] = []
        details: Dict[str, Any] = {}
        health = self.health()
        details["health"] = health

        status = str(health.get("overall_status") or health.get("status") or "").lower()
        if status in {"critical", "error", "down"}:
            issues.append(f"core_status_{status or 'unknown'}")

        metrics = health.get("metrics") or {}
        if metrics.get("web_status") in {"down", "error"}:
            issues.append("web_unhealthy")
        if metrics.get("ipc_status") in {"down", "error"}:
            issues.append("ipc_unhealthy")

        ok = len(issues) == 0
        return VerificationResult(ok=ok, issues=issues, details=details)

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        try:
            self.hub.refresh_health_cache()
        except Exception:
            pass
        try:
            result = self.hub.self_healing.handle_failure(
                f"hub-core:{reason}", task_id=None
            )
            logger.info(f"Hub core repair attempt {attempt}: {result}")
            return {"ok": True, "action": "self_healing", "result": result}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "reason": reason}

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        if capability in {"core.health", "core.status"}:
            return self.hub.get_health_summary_cached()
        if capability == "core.hives.status":
            try:
                return self.hub.module_registry.status_all()
            except Exception as exc:
                return {"error": str(exc)}
        if capability == "core.repairs":
            reason = args.get("reason") or args.get("error") or "manual_trigger"
            task_id = args.get("task_id")
            return self.hub.self_healing.handle_failure(
                f"hub-core:{reason}", task_id=task_id
            )
        if capability == "core.events":
            return {"ok": True, "status": "available"}
        raise RuntimeError(f"Unsupported capability for hub-core: {capability}")


@dataclass
class MerlinKernel(ModuleKernel):
    hub: Any
    manifest: Any

    module_id: str = "merlin"
    display_name: str = "Merlin"

    def _manager(self):
        return self.hub.merlin

    def _plugin_dir(self) -> Path:
        return self.manifest.root / "plugins"

    def _plugin_paths(self) -> List[Path]:
        plugin_dir = self._plugin_dir()
        if not plugin_dir.exists():
            return []
        return sorted(
            path
            for path in plugin_dir.glob("*.py")
            if path.is_file() and not path.name.startswith("__")
        )

    def _load_plugin(self, plugin_id: str) -> Tuple[Optional[Any], Dict[str, Any]]:
        plugin_path = self._plugin_dir() / f"{plugin_id}.py"
        if not plugin_path.exists():
            return None, {
                "ok": False,
                "error": "plugin_not_found",
                "plugin": plugin_id,
            }
        spec = importlib.util.spec_from_file_location(
            f"merlin_plugin_{plugin_id}", plugin_path
        )
        if spec is None or spec.loader is None:
            return None, {
                "ok": False,
                "error": "plugin_load_failed",
                "plugin": plugin_id,
            }
        module = importlib.util.module_from_spec(spec)
        merlin_root = str(self.manifest.root)
        if merlin_root not in sys.path:
            sys.path.insert(0, merlin_root)
        try:
            spec.loader.exec_module(module)
        except Exception as exc:
            return None, {
                "ok": False,
                "error": "plugin_import_failed",
                "plugin": plugin_id,
                "detail": str(exc),
            }
        get_plugin = getattr(module, "get_plugin", None)
        if not callable(get_plugin):
            return None, {
                "ok": False,
                "error": "missing_get_plugin",
                "plugin": plugin_id,
            }
        try:
            plugin = get_plugin()
        except Exception as exc:
            return None, {
                "ok": False,
                "error": "plugin_init_failed",
                "plugin": plugin_id,
                "detail": str(exc),
            }
        return plugin, {
            "ok": True,
            "plugin": plugin_id,
            "path": str(plugin_path),
        }

    def _plugin_info(self, plugin_id: str) -> Dict[str, Any]:
        plugin, meta = self._load_plugin(plugin_id)
        if not plugin:
            return meta
        info = {"name": plugin_id}
        if hasattr(plugin, "get_info"):
            try:
                info = plugin.get_info() or info
            except Exception as exc:
                meta["info_error"] = str(exc)
        meta["info"] = info
        return meta

    def _list_plugins(self) -> Dict[str, Any]:
        plugins: List[Dict[str, Any]] = []
        for path in self._plugin_paths():
            plugin_id = path.stem
            plugins.append(self._plugin_info(plugin_id))
        return {"ok": True, "count": len(plugins), "plugins": plugins}

    def _run_plugin(self, plugin_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
        plugin, meta = self._load_plugin(plugin_id)
        if not plugin:
            return meta
        if not hasattr(plugin, "execute"):
            return {
                "ok": False,
                "error": "missing_execute",
                "plugin": plugin_id,
                "path": meta.get("path"),
            }
        raw_args = args.get("args") if isinstance(args, dict) else None
        raw_kwargs = args.get("kwargs") if isinstance(args, dict) else None
        call_args = raw_args if isinstance(raw_args, list) else []
        call_kwargs = raw_kwargs if isinstance(raw_kwargs, dict) else {}
        try:
            result = plugin.execute(*call_args, **call_kwargs)
        except Exception as exc:
            return {
                "ok": False,
                "error": "plugin_execute_failed",
                "plugin": plugin_id,
                "detail": str(exc),
            }
        return {
            "ok": True,
            "plugin": plugin_id,
            "result": result,
        }

    def capabilities(self) -> List[str]:
        caps: List[str] = [
            "merlin.status",
            "merlin.start",
            "merlin.stop",
            "merlin.restart",
            "merlin.plugin.list",
            "merlin.plugin.info",
            "merlin.plugin.run",
        ]
        for path in self._plugin_paths():
            caps.append(f"merlin.plugin.{path.stem}")
        return caps

    def health(self) -> Dict[str, Any]:
        status = self._manager().status()
        status["plugin_count"] = len(self._plugin_paths())
        return status

    def verify(self) -> VerificationResult:
        issues: List[str] = []
        details: Dict[str, Any] = {}

        status = self._manager().status()
        details["status"] = status

        if not status.get("available"):
            issues.append("launcher_missing")

        require_running = (
            str(
                (
                    self.hub.config
                    and getattr(self.hub.config, "merlin_required", None)
                )
                or ""
            ).lower()
            in {"1", "true", "yes", "on"}
        )
        require_running = require_running or bool(
            (self.manifest.hive or {}).get("verification", {}).get("expect_running")
        )
        require_running = require_running or (
            str(os.getenv("AAS_MERLIN_REQUIRED", "")).lower()
            in {"1", "true", "yes", "on"}
        )
        autostart = str(os.getenv("AAS_AUTOSTART_MERLIN", "")).lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        require_running = require_running or autostart
        if require_running and not status.get("running"):
            issues.append("merlin_not_running")

        plugin_dir = self._plugin_dir()
        if not plugin_dir.exists():
            issues.append("plugins_dir_missing")
        else:
            details["plugins_dir"] = str(plugin_dir)

        ok = len(issues) == 0
        return VerificationResult(ok=ok, issues=issues, details=details)

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        status = self._manager().status()
        if not status.get("available"):
            return {"ok": False, "error": "launcher_missing", "reason": reason}

        if not status.get("running"):
            result = self._manager().start()
            logger.info(f"Merlin repair start attempt {attempt}: {result}")
            return {"ok": result.get("ok", False), "action": "start", "result": result}

        if attempt > 1:
            result = self._manager().restart()
            logger.info(f"Merlin repair restart attempt {attempt}: {result}")
            return {
                "ok": result.get("ok", False),
                "action": "restart",
                "result": result,
            }

        return {"ok": True, "action": "noop", "reason": "already_running"}

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        if capability == "merlin.status":
            return self._manager().status()
        if capability == "merlin.start":
            return self._manager().start()
        if capability == "merlin.stop":
            force = bool(args.get("force", False))
            timeout = int(args.get("timeout", 5))
            return self._manager().stop(force=force, timeout=timeout)
        if capability == "merlin.restart":
            return self._manager().restart()
        if capability == "merlin.plugin.list":
            return self._list_plugins()
        if capability == "merlin.plugin.info":
            plugin_id = (args or {}).get("plugin")
            if not plugin_id:
                return {"ok": False, "error": "missing_plugin"}
            return self._plugin_info(str(plugin_id))
        if capability == "merlin.plugin.run":
            plugin_id = (args or {}).get("plugin")
            if not plugin_id:
                return {"ok": False, "error": "missing_plugin"}
            return self._run_plugin(str(plugin_id), args or {})
        if capability.startswith("merlin.plugin."):
            plugin_id = capability.split("merlin.plugin.", 1)[1]
            return self._plugin_info(plugin_id)
        raise RuntimeError(f"Unsupported capability for merlin: {capability}")


@dataclass
class MaelstromKernel(ModuleKernel):
    hub: Any
    manifest: Any

    module_id: str = "maelstrom"
    display_name: str = "Maelstrom"
    _gateway: Optional[Any] = field(default=None, init=False, repr=False)

    def _get_gateway(self):
        if self._gateway is None:
            from core.integrations.maelstrom_gateway import MaelstromGateway
            from core.integrations.maelstrom_grpc import MaelstromGrpcClient
            from core.integrations.maelstrom_ipc import MaelstromIpcClient

            ipc_root = (
                os.getenv("AAS_MAELSTROM_IPC_ROOT")
                or os.getenv("AAS_IPC_ROOT")
                or "artifacts/ipc"
            )
            self._gateway = MaelstromGateway(
                grpc_client=MaelstromGrpcClient(),
                file_client=MaelstromIpcClient(ipc_root=Path(ipc_root)),
            )
        return self._gateway

    def _resolve_snapshot_path(self) -> Optional[Path]:
        snapshot_path = os.getenv("MAELSTROM_SNAPSHOT_PATH")
        candidates = [
            Path(snapshot_path) if snapshot_path else None,
            Path("Maelstrom/src/ProjectMaelstrom/Scripts/.cache/snapshot.json"),
            Path("Maelstrom/src/Scripts/.cache/snapshot.json"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _snapshot_payload(self) -> Dict[str, Any]:
        snapshot_path = self._resolve_snapshot_path()
        if not snapshot_path:
            return {"ok": False, "error": "snapshot_missing"}
        try:
            payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return {"ok": False, "error": str(exc), "path": str(snapshot_path)}
        try:
            age_seconds = max(0.0, time.time() - snapshot_path.stat().st_mtime)
        except Exception:
            age_seconds = None
        return {
            "ok": True,
            "path": str(snapshot_path),
            "age_seconds": age_seconds,
            "snapshot": payload,
        }

    def capabilities(self) -> List[str]:
        return [
            "maelstrom.status",
            "maelstrom.snapshot.latest",
            "maelstrom.command.batch",
        ]

    def health(self) -> Dict[str, Any]:
        gateway = self._get_gateway()
        grpc_available = (
            gateway.grpc_client.is_available()
            if getattr(gateway, "grpc_client", None)
            else False
        )
        snapshot_path = self._resolve_snapshot_path()
        snapshot_age = None
        if snapshot_path:
            try:
                snapshot_age = max(0.0, time.time() - snapshot_path.stat().st_mtime)
            except Exception:
                snapshot_age = None
        transport = None
        try:
            transport = gateway.select_transport().value
        except Exception:
            transport = None
        return {
            "grpc_available": grpc_available,
            "snapshot_available": bool(snapshot_path),
            "snapshot_path": str(snapshot_path) if snapshot_path else None,
            "snapshot_age_seconds": snapshot_age,
            "transport": transport or "none",
        }

    def verify(self) -> VerificationResult:
        issues: List[str] = []
        details: Dict[str, Any] = {}
        health = self.health()
        details["health"] = health

        require_running = bool(
            (self.manifest.hive or {}).get("verification", {}).get("expect_running")
        )
        require_running = require_running or (
            str(os.getenv("AAS_MAELSTROM_REQUIRED", "")).lower()
            in {"1", "true", "yes", "on"}
        )
        if require_running and not (
            health.get("grpc_available") or health.get("snapshot_available")
        ):
            issues.append("maelstrom_unavailable")

        return VerificationResult(ok=len(issues) == 0, issues=issues, details=details)

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        try:
            runtime = getattr(self.hub, "plugin_runtime", None)
            if runtime is not None:
                installed = runtime.list_installed()
                if "maelstrom" in installed:
                    import asyncio

                    asyncio.run(runtime.start_plugin("maelstrom"))
                    return {
                        "ok": True,
                        "action": "runtime_start",
                        "attempt": attempt,
                    }
        except Exception as exc:
            return {"ok": False, "error": str(exc), "reason": reason}

        try:
            result = self.hub.self_healing.handle_failure(
                f"maelstrom:{reason}", task_id=None
            )
            return {"ok": True, "action": "self_healing", "result": result}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "reason": reason}

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        if capability == "maelstrom.status":
            return self.health()
        if capability == "maelstrom.snapshot.latest":
            return self._snapshot_payload()
        if capability == "maelstrom.command.batch":
            commands = args.get("commands") or []
            return self._get_gateway().send_command_batch(commands)
        raise RuntimeError(f"Unsupported capability for maelstrom: {capability}")


@dataclass
class LocalAgentKernel(ModuleKernel):
    hub: Any
    manifest: Any

    module_id: str = "local-agent"
    display_name: str = "Local Agent Host"

    def _manager(self):
        return self.hub.local_agent

    def capabilities(self) -> List[str]:
        return [
            "local_agent.status",
            "local_agent.start",
            "local_agent.stop",
            "local_agent.restart",
            "local_agent.info",
            "local_agent.tunnel.start",
            "local_agent.tunnel.stop",
            "local_agent.tunnel.status",
        ]

    def health(self) -> Dict[str, Any]:
        try:
            return self._manager().health_summary()
        except Exception as exc:
            return {"status": "unknown", "error": str(exc)}

    def verify(self) -> VerificationResult:
        issues: List[str] = []
        details: Dict[str, Any] = {}
        status = self._manager().status(check_http=True)
        details["status"] = status

        require_running = (
            str(
                (
                    self.hub.config
                    and getattr(self.hub.config, "local_agent_required", None)
                )
                or ""
            ).lower()
            in {"1", "true", "yes", "on"}
        )
        require_running = require_running or (
            str(os.getenv("AAS_LOCAL_AGENT_REQUIRED", "")).lower()
            in {"1", "true", "yes", "on"}
        )
        autostart = str(os.getenv("AAS_AUTOSTART_LOCAL_AGENT", "")).lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        require_running = require_running or autostart

        if not status.get("available"):
            issues.append("plugin_missing")
        if require_running and not status.get("process_running"):
            issues.append("local_agent_not_running")
        if require_running and status.get("reachable") is False:
            issues.append("local_agent_unreachable")

        return VerificationResult(ok=len(issues) == 0, issues=issues, details=details)

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        status = self._manager().status(check_http=False)
        if not status.get("available"):
            return {"ok": False, "error": "plugin_missing", "reason": reason}

        if not status.get("process_running"):
            result = self._manager().start(wait=True)
            return {"ok": result.get("ok", False), "action": "start", "result": result}

        if attempt > 1:
            result = self._manager().restart(wait=True)
            return {
                "ok": result.get("ok", False),
                "action": "restart",
                "result": result,
            }

        return {"ok": True, "action": "noop", "reason": "already_running"}

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        if capability == "local_agent.status":
            return self._manager().status(
                host=args.get("host"), port=args.get("port"), check_http=True
            )
        if capability == "local_agent.start":
            return self._manager().start(
                host=args.get("host"),
                port=args.get("port"),
                token=args.get("token"),
                wait=bool(args.get("wait", False)),
            )
        if capability == "local_agent.stop":
            return self._manager().stop(force=bool(args.get("force", False)))
        if capability == "local_agent.restart":
            return self._manager().restart(
                host=args.get("host"),
                port=args.get("port"),
                token=args.get("token"),
                wait=bool(args.get("wait", False)),
            )
        if capability == "local_agent.info":
            return self._manager().info(
                host=args.get("host"), port=args.get("port"), token=args.get("token")
            )
        if capability == "local_agent.tunnel.start":
            return self._manager().tunnel_start(
                provider=args.get("provider"),
                funnel=args.get("funnel"),
                host=args.get("host"),
                port=args.get("port"),
                token=args.get("token"),
                roots=args.get("roots"),
                require_security=bool(args.get("require_security", True)),
            )
        if capability == "local_agent.tunnel.stop":
            return self._manager().tunnel_stop(
                host=args.get("host"),
                port=args.get("port"),
                token=args.get("token"),
            )
        if capability == "local_agent.tunnel.status":
            return self._manager().tunnel_status(
                host=args.get("host"),
                port=args.get("port"),
                token=args.get("token"),
            )
        raise RuntimeError(f"Unsupported capability for local-agent: {capability}")


@dataclass
class MyFortressKernel(ModuleKernel):
    hub: Any
    manifest: Any

    module_id: str = "myfortress"
    display_name: str = "MyFortress"
    _client: Optional[Any] = field(default=None, init=False, repr=False)

    def _get_client(self):
        if self._client is None:
            from core.integrations.myfortress_client import MyFortressClient

            self._client = MyFortressClient()
        return self._client

    def capabilities(self) -> List[str]:
        return [
            "myfortress.health",
            "myfortress.info",
            "myfortress.capabilities",
            "myfortress.snapshot",
            "myfortress.device.control",
        ]

    def health(self) -> Dict[str, Any]:
        client = self._get_client()
        result = client.health()
        result["base_url"] = getattr(client, "base_url", None)
        return result

    def verify(self) -> VerificationResult:
        issues: List[str] = []
        details: Dict[str, Any] = {}
        health = self.health()
        details["health"] = health
        success = bool(health.get("success"))

        require_running = (
            str(
                (
                    self.hub.config
                    and getattr(self.hub.config, "myfortress_required", None)
                )
                or ""
            ).lower()
            in {"1", "true", "yes", "on"}
        )
        require_running = require_running or (
            str(os.getenv("AAS_MYFORTRESS_REQUIRED", "")).lower()
            in {"1", "true", "yes", "on"}
        )

        if require_running and not success:
            issues.append("myfortress_unreachable")

        return VerificationResult(ok=len(issues) == 0, issues=issues, details=details)

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        try:
            result = self.hub.self_healing.handle_failure(
                f"myfortress:{reason}", task_id=None
            )
            return {"ok": True, "action": "self_healing", "result": result}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "reason": reason}

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        client = self._get_client()
        if capability == "myfortress.health":
            return client.health()
        if capability == "myfortress.info":
            return client._get("/info")
        if capability == "myfortress.capabilities":
            return client._get("/capabilities")
        if capability == "myfortress.snapshot":
            return client.snapshot(
                include_home_assistant=bool(
                    args.get("include_home_assistant", True)
                ),
                include_frigate=bool(args.get("include_frigate", False)),
                include_frigate_cameras=bool(
                    args.get("include_frigate_cameras", False)
                ),
                home_assistant_entities=args.get("home_assistant_entities"),
            )
        if capability == "myfortress.device.control":
            control = args.get("control")
            if not isinstance(control, dict):
                device_id = args.get("device_id")
                action = args.get("action")
                value = args.get("value")
                if not device_id or not action:
                    return {"success": False, "error": "device_id and action required"}
                control = client.build_device_control(device_id, action, value)
            return client.apply_device_control(control)
        raise RuntimeError(f"Unsupported capability for myfortress: {capability}")


@dataclass
class AndroidAppKernel(ModuleKernel):
    hub: Any
    manifest: Any

    module_id: str = "android"
    display_name: str = "Android App"

    def _manifest_payload(self) -> Dict[str, Any]:
        try:
            from core.plugin_manifest import load_manifest

            root = self.manifest.root if self.manifest else Path("AndroidApp")
            payload = load_manifest(root)
            return payload or {}
        except Exception:
            return {}

    def capabilities(self) -> List[str]:
        return [
            "android_app.status",
            "android_app.capabilities",
        ]

    def health(self) -> Dict[str, Any]:
        payload = self._manifest_payload()
        return {
            "available": bool(payload),
            "manifest": payload,
        }

    def verify(self) -> VerificationResult:
        issues: List[str] = []
        payload = self._manifest_payload()
        if not payload:
            issues.append("manifest_missing")

        require = str(os.getenv("AAS_ANDROID_REQUIRED", "")).lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        if require and not payload:
            issues.append("android_app_unavailable")

        return VerificationResult(ok=len(issues) == 0, issues=issues, details=payload)

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        try:
            result = self.hub.self_healing.handle_failure(
                f"android_app:{reason}", task_id=None
            )
            return {"ok": True, "action": "self_healing", "result": result}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "reason": reason}

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        payload = self._manifest_payload()
        if capability == "android_app.status":
            return {
                "ok": bool(payload),
                "manifest": payload,
                "message": "Android app status is available via manifest only.",
            }
        if capability == "android_app.capabilities":
            return {"ok": True, "capabilities": payload.get("capabilities", [])}
        raise RuntimeError(f"Unsupported capability for android: {capability}")


@dataclass
class PluginShelfKernel(ModuleKernel):
    hub: Any
    manifest: Any

    module_id: str = ""
    display_name: str = ""
    plugin_paths: List[Path] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.module_id:
            self.module_id = getattr(self.manifest, "module_id", "module")
        if not self.display_name:
            self.display_name = getattr(self.manifest, "name", self.module_id)
        self.plugin_paths = self._resolve_plugin_paths()

    def _resolve_plugin_paths(self) -> List[Path]:
        paths: List[Path] = []
        root = getattr(self.manifest, "root", None) or Path.cwd()
        plugin_config = getattr(self.manifest, "plugins", {}) or {}
        configured = plugin_config.get("paths") or []
        if not configured:
            configured = ["plugins"]
        for entry in configured:
            candidate = Path(entry)
            if not candidate.is_absolute():
                candidate = root / candidate
            paths.append(candidate)
        return paths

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
                        entries.append(f"{root.name}/{item.name}")
                    elif item.is_file() and item.suffix == ".py":
                        entries.append(f"{root.name}/{item.name}")
            except Exception:
                continue
        return sorted(set(entries))

    def capabilities(self) -> List[str]:
        base = self.module_id or "module"
        return [f"{base}.status", f"{base}.plugins.list"]

    def health(self) -> Dict[str, Any]:
        plugins = self._list_plugins()
        return {
            "module": self.module_id,
            "plugin_paths": [str(p) for p in self.plugin_paths],
            "plugin_count": len(plugins),
        }

    def verify(self) -> VerificationResult:
        issues: List[str] = []
        missing = [str(p) for p in self.plugin_paths if not p.exists()]
        if missing:
            issues.append("plugin_paths_missing")
        return VerificationResult(
            ok=len(issues) == 0,
            issues=issues,
            details={"missing_paths": missing},
        )

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        return {"ok": False, "error": "manual_action_required", "reason": reason}

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        base = self.module_id or "module"
        if capability == f"{base}.status":
            return self.health()
        if capability == f"{base}.plugins.list":
            return {"plugins": self._list_plugins()}
        raise RuntimeError(
            f"Unsupported capability for {self.module_id or 'module'}: {capability}"
        )


@dataclass
class ProjectShellKernel(ModuleKernel):
    hub: Any
    manifest: Any

    module_id: str = ""
    display_name: str = ""

    def __post_init__(self) -> None:
        if not self.module_id:
            self.module_id = getattr(self.manifest, "module_id", "module")
        if not self.display_name:
            self.display_name = getattr(self.manifest, "name", self.module_id)

    def _root(self) -> Path:
        root = getattr(self.manifest, "root", None)
        return root if isinstance(root, Path) else Path.cwd()

    def _project_entries(self) -> List[Dict[str, Any]]:
        root = self._root()
        patterns = [
            ("dotnet", "*.csproj"),
            ("dotnet", "*.sln"),
            ("python", "pyproject.toml"),
            ("node", "package.json"),
            ("manifest", "manifest.json"),
            ("aas-plugin", "aas-plugin.json"),
            ("aas-module", "aas-module.json"),
        ]
        entries: List[Dict[str, Any]] = []
        for kind, pattern in patterns:
            for path in root.glob(pattern):
                entries.append(
                    {"type": kind, "path": str(path.relative_to(root))}
                )
        return entries

    def capabilities(self) -> List[str]:
        base = self.module_id or "module"
        return [f"{base}.status", f"{base}.projects.list"]

    def health(self) -> Dict[str, Any]:
        projects = self._project_entries()
        return {
            "module": self.module_id,
            "root": str(self._root()),
            "project_count": len(projects),
            "projects": projects,
        }

    def verify(self) -> VerificationResult:
        projects = self._project_entries()
        issues: List[str] = []
        if not projects:
            issues.append("project_files_missing")
        return VerificationResult(
            ok=len(issues) == 0, issues=issues, details={"projects": projects}
        )

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        return {"ok": False, "error": "manual_action_required", "reason": reason}

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        base = self.module_id or "module"
        if capability == f"{base}.status":
            return self.health()
        if capability == f"{base}.projects.list":
            return {"projects": self._project_entries()}
        raise RuntimeError(
            f"Unsupported capability for {self.module_id or 'module'}: {capability}"
        )
