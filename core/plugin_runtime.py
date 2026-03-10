from __future__ import annotations

import asyncio
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, Optional, List, cast

from loguru import logger
from pydantic import SecretStr

from core.db_repositories import ConfigRepository
from core.plugin_installer import (
    PluginInstaller,
    PluginLock,
    _resolve_git_commit,
    _venv_python,
)
from core.plugin_repo_catalog import (
    PluginRepoCatalog,
    PluginRepoEntry,
    DEFAULT_REPO_CATALOG_PATH,
)
from core.plugin_rpc import JsonRpcStream
from core.plugin_manifest import load_manifest
from core.plugin_registry import resolve_plugin_path
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


@dataclass
class PluginRuntimeSpec:
    plugin_id: str
    version: str
    python_exe: Path
    venv_path: Optional[Path] = None
    entry_point: Optional[str] = None
    source_root: Optional[Path] = None


class PluginProcess:
    def __init__(self, spec: PluginRuntimeSpec, hub: Optional[Any] = None) -> None:
        self.spec = spec
        self.hub = hub
        self.process: Optional[asyncio.subprocess.Process] = None
        self.rpc: Optional[JsonRpcStream] = None
        self._reader_task: Optional[asyncio.Task] = None
        self._stderr_task: Optional[asyncio.Task] = None
        self.hello: Optional[Dict[str, Any]] = None

    async def start(self) -> None:
        python_exe = self.spec.python_exe
        cmd = [
            str(python_exe),
            "-m",
            "core.plugin_runner",
            "--plugin-id",
            self.spec.plugin_id,
        ]
        if self.spec.entry_point:
            cmd += ["--entrypoint", self.spec.entry_point]

        env = os.environ.copy()
        repo_root = Path(__file__).resolve().parent.parent
        env["PYTHONPATH"] = os.pathsep.join(
            [str(repo_root), env.get("PYTHONPATH", "")]
        ).strip(os.pathsep)
        if self.spec.source_root:
            env.setdefault("AAS_PLUGIN_SOURCE_ROOT", str(self.spec.source_root))
        manifest_payload = _resolve_runtime_manifest(self.spec.plugin_id)
        if manifest_payload:
            env["AAS_PLUGIN_MANIFEST"] = json.dumps(manifest_payload)

        self.process = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        assert self.process.stdout and self.process.stdin and self.process.stderr
        self.rpc = JsonRpcStream(self.process.stdout, self.process.stdin)
        self.rpc.add_handler("plugin.hello", self._handle_hello)
        self._register_hub_handlers()
        self._reader_task = asyncio.create_task(self.rpc.handle_incoming())
        self._stderr_task = asyncio.create_task(self._drain_stderr())

    async def stop(self, timeout: float = 5.0) -> None:
        if self.rpc:
            try:
                await asyncio.wait_for(
                    self.rpc.send_request("plugin.shutdown"), timeout=1.5
                )
            except Exception:
                pass
        if self.process and self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=timeout)
            except asyncio.TimeoutError:
                self.process.kill()
        if self._reader_task:
            self._reader_task.cancel()
        if self._stderr_task:
            self._stderr_task.cancel()

    async def request(
        self, method: str, params: Optional[Dict[str, Any]] = None
    ) -> Any:
        if not self.rpc:
            raise RuntimeError("Plugin process not started")
        return await self.rpc.send_request(method, params)

    async def _handle_hello(self, **payload: Any) -> None:
        self.hello = payload
        logger.info(f"Plugin {self.spec.plugin_id} hello: {payload}")
        if self.hub:
            self.hub.events.emit(
                "plugin.hello",
                payload,
                source_component="plugin-runtime",
                source_plugin=self.spec.plugin_id,
            )
            if hasattr(self.hub, "register_runtime_plugin"):
                try:
                    self.hub.register_runtime_plugin(self.spec.plugin_id, payload)
                except Exception as exc:
                    logger.warning(
                        f"Failed to register runtime plugin {self.spec.plugin_id}: {exc}"
                    )

    def _register_hub_handlers(self) -> None:
        if not self.rpc:
            return
        hub = self.hub
        plugin_id = self.spec.plugin_id
        # loguru's logger is dynamically typed; keep typecheckers happy.
        log: Any = cast(Any, logger).bind(plugin=plugin_id)

        async def hub_log(
            level: str, message: str, fields: Optional[Dict[str, Any]] = None
        ) -> Dict[str, Any]:
            bound: Any = cast(Any, log).bind(**fields) if fields else log
            bound.log(level.upper(), message)
            return {"ok": True}

        async def hub_events_emit(
            name: str,
            payload: Optional[Dict[str, Any]] = None,
            severity: str = "info",
            trace_id: Optional[str] = None,
            correlation_id: Optional[str] = None,
        ) -> Dict[str, Any]:
            if not hub:
                raise RuntimeError("Hub not available")
            if trace_id is None and isinstance(payload, dict):
                trace_id = payload.get("trace_id") or payload.get("traceId")
            if correlation_id is None and isinstance(payload, dict):
                correlation_id = payload.get("correlation_id") or payload.get(
                    "correlationId"
                )
            hub.events.emit(
                name,
                payload or {},
                source_component="plugin-runtime",
                source_plugin=plugin_id,
                severity=severity,
                trace_id=trace_id,
                correlation_id=correlation_id,
            )
            return {"ok": True}

        async def hub_agent_message(
            agent_id: Optional[str] = None,
            payload: Optional[Dict[str, Any]] = None,
            message_type: str = "message",
            metadata: Optional[Dict[str, Any]] = None,
        ) -> Dict[str, Any]:
            if not hub:
                raise RuntimeError("Hub not available")
            gateway = getattr(hub, "agent_gateway", None)
            if gateway is None:
                raise RuntimeError("Agent gateway not available")
            source_id = agent_id or plugin_id
            data = {
                "source": source_id,
                "message_type": message_type,
                "payload": payload or {},
                "metadata": metadata or {},
            }
            await gateway.receive_from_agent(
                data, transport="plugin", agent_id=source_id
            )
            return {"ok": True}

        async def hub_config_get(key: Optional[str] = None) -> Dict[str, Any]:
            if not hub:
                raise RuntimeError("Hub not available")
            data = hub.config.model_dump()
            if key:
                value = data.get(key)
                return {"key": key, "value": _serialize_config_value(value)}
            return {"config": _serialize_config(data)}

        async def hub_secrets_get(name: str) -> Dict[str, Any]:
            if not hub:
                raise RuntimeError("Hub not available")
            env_key = f"AAS_SECRET_{plugin_id}_{name}".upper()
            if env_key in os.environ:
                return {"key": name, "value": os.environ[env_key]}
            env_fallback = name.upper()
            if env_fallback in os.environ:
                return {"key": name, "value": os.environ[env_fallback]}

            if hasattr(hub.config, name):
                value = getattr(hub.config, name)
                if isinstance(value, SecretStr):
                    return {"key": name, "value": value.get_secret_value()}

            secret_key = f"secret:{plugin_id}:{name}"
            with hub.db.get_session() as session:
                value = ConfigRepository.get(session, secret_key)
            return {"key": name, "value": value}

        async def hub_storage_kv_get(key: str) -> Dict[str, Any]:
            if not hub:
                raise RuntimeError("Hub not available")
            storage_key = f"plugin:{plugin_id}:{key}"
            with hub.db.get_session() as session:
                value = ConfigRepository.get(session, storage_key)
            return {"key": key, "value": value}

        async def hub_storage_kv_put(
            key: str,
            value: Any,
            value_type: Optional[str] = None,
            description: Optional[str] = None,
        ) -> Dict[str, Any]:
            if not hub:
                raise RuntimeError("Hub not available")
            storage_key = f"plugin:{plugin_id}:{key}"
            inferred_type = value_type
            if inferred_type is None:
                inferred_type = "json" if isinstance(value, (dict, list)) else "string"
            with hub.db.get_session() as session:
                ConfigRepository.set(
                    session,
                    storage_key,
                    value,
                    value_type=inferred_type,
                    description=description,
                    is_secret=False,
                )
            return {"ok": True}

        async def hub_plugin_invoke(
            plugin_id: str,
            command: str,
            args: Optional[Dict[str, Any]] = None,
        ) -> Any:
            """Invoke a command on another plugin via the hub runtime.

            This is the supported way for runtime plugins to compose other plugins
            without importing them.
            """

            if not hub:
                raise RuntimeError("Hub not available")
            runtime = getattr(hub, "plugin_runtime", None)
            if runtime is None:
                raise RuntimeError("Plugin runtime not available")
            return await runtime.invoke_command(plugin_id, command, args=args or {})

        self.rpc.add_handler("hub.log", hub_log)
        self.rpc.add_handler("hub.events.emit", hub_events_emit)
        self.rpc.add_handler("hub.agent.message", hub_agent_message)
        self.rpc.add_handler("hub.config.get", hub_config_get)
        self.rpc.add_handler("hub.secrets.get", hub_secrets_get)
        self.rpc.add_handler("hub.storage.kv_get", hub_storage_kv_get)
        self.rpc.add_handler("hub.storage.kv_put", hub_storage_kv_put)
        self.rpc.add_handler("hub.plugin.invoke", hub_plugin_invoke)

    async def _drain_stderr(self) -> None:
        assert self.process and self.process.stderr
        while True:
            line = await self.process.stderr.readline()
            if not line:
                break
            logger.warning(
                f"[plugin:{self.spec.plugin_id}] {line.decode('utf-8').rstrip()}"
            )


def _resolve_runtime_manifest(plugin_id: str) -> Optional[Dict[str, Any]]:
    try:
        path = resolve_plugin_path(plugin_id) or (Path("plugins") / plugin_id)
        manifest = load_manifest(path)
        if manifest:
            return manifest
    except Exception as exc:
        logger.debug(f"Runtime manifest lookup failed for {plugin_id}: {exc}")
    return None


class PluginRuntimeManager(LifecycleStateMixin):
    def __init__(
        self,
        lock: Optional[PluginLock] = None,
        installer: Optional[PluginInstaller] = None,
        hub: Optional[Any] = None,
    ) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.lock = lock or PluginLock()
        self.installer = installer or PluginInstaller(lock=self.lock)
        self.hub = hub
        self._processes: Dict[str, PluginProcess] = {}
        self._scheduler_task: Optional[asyncio.Task] = None
        self._update_task: Optional[asyncio.Task] = None
        self._auto_update_enabled = False
        self._auto_update_interval = 3600
        self._repo_catalog: Optional[PluginRepoCatalog] = None
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        running_count = len(self._processes)
        health_status = (
            HealthStatus.HEALTHY
            if self.lifecycle_state == LifecycleState.RUNNING
            else HealthStatus.DEGRADED
        )
        payload = (
            StatusPayloadBuilder(service_name="PluginRuntimeManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("running_plugins", running_count)
            .with_metric("auto_update_enabled", self._auto_update_enabled)
            .with_metric("auto_update_interval", self._auto_update_interval)
            .with_metric("scheduler_enabled", self._scheduler_task is not None)
            .build()
        )
        payload["type"] = "PluginRuntimeManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "lock_available": self.lock is not None,
            "installer_available": self.installer is not None,
            "process_registry_accessible": isinstance(self._processes, dict),
            "repo_catalog_cache_valid": self._repo_catalog is None
            or isinstance(self._repo_catalog, PluginRepoCatalog),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"PluginRuntimeManager healthy with {len(self._processes)} running plugin(s)",
            checks=checks,
        )

    def list_installed(self) -> Dict[str, PluginRuntimeSpec]:
        specs: Dict[str, PluginRuntimeSpec] = {}
        for entry in self.lock.load():
            runtime = entry.get("runtime", {})
            venv_path = Path(runtime["path"])
            specs[entry["id"]] = PluginRuntimeSpec(
                plugin_id=entry["id"],
                version=entry["version"],
                python_exe=_venv_python(venv_path),
                venv_path=venv_path,
                entry_point=entry.get("entry_point"),
            )
        return specs

    def resolve_spec(self, plugin_id: str) -> Optional[PluginRuntimeSpec]:
        """Resolve a runtime spec from either installed plugins or in-tree source.

        Installed runtime plugins have an isolated venv. In-tree source plugins run
        out-of-process using the hub's current python interpreter by default.
        """

        installed = self.list_installed().get(plugin_id)
        if installed:
            return installed

        source_root = resolve_plugin_path(plugin_id)
        if not source_root:
            repo_plugins_root = Path(__file__).resolve().parent.parent / "plugins"
            fallback = repo_plugins_root / plugin_id
            if fallback.exists():
                source_root = fallback
            else:
                return None

        plugin_root: Path
        entry: Optional[str] = None
        version = "0.0.0"

        if source_root.is_file() and source_root.suffix == ".py":
            plugin_root = source_root.parent
            entry = str(source_root)
        else:
            plugin_root = source_root
            manifest = None
            try:
                manifest = load_manifest(plugin_root)
            except Exception:
                manifest = None
            if manifest:
                version = str(manifest.get("version") or version)
                entry = manifest.get("entry")
            if not entry:
                entry = "plugin.py"

            # Resolve entry path if it looks like a file.
            if isinstance(entry, str) and ":" not in entry:
                entry_path = (plugin_root / entry).resolve()
                if not entry_path.exists():
                    entry_path = (plugin_root / "plugin.py").resolve()
                if not entry_path.exists() or entry_path.suffix != ".py":
                    return None
                entry = str(entry_path)

        return PluginRuntimeSpec(
            plugin_id=plugin_id,
            version=version,
            python_exe=Path(sys.executable),
            venv_path=None,
            entry_point=str(entry) if entry else None,
            source_root=plugin_root,
        )

    def can_start(self, plugin_id: str) -> bool:
        return self.resolve_spec(plugin_id) is not None

    def list_catalog(self) -> List[PluginRepoEntry]:
        return self._get_repo_catalog().list()

    def install_from_catalog(self, plugin_id: str, ref: Optional[str] = None) -> Any:
        entry = self._get_repo_catalog().get(plugin_id)
        if not entry:
            raise RuntimeError(f"No catalog entry for plugin '{plugin_id}'")
        use_ref = ref or entry.ref
        record = self.installer.install_git(plugin_id, entry.url, use_ref)
        self._schedule_repo_post_install(entry)
        return record

    def _get_repo_catalog(self) -> PluginRepoCatalog:
        if self._repo_catalog is not None:
            return self._repo_catalog
        if self.hub and hasattr(self.hub, "config"):
            path = Path(self.hub.config.plugin_repo_registry_path)
        else:
            path = DEFAULT_REPO_CATALOG_PATH
        self._repo_catalog = PluginRepoCatalog(path)
        return self._repo_catalog

    def list_running(self) -> Dict[str, Dict[str, Any]]:
        running: Dict[str, Dict[str, Any]] = {}
        for plugin_id, process in self._processes.items():
            pid = process.process.pid if process.process else None
            running[plugin_id] = {"pid": pid, "hello": process.hello}
        return running

    def list_jobs(self, plugin_id: str) -> Optional[list[Any]]:
        process = self._processes.get(plugin_id)
        if not process or not process.hello:
            return None
        return process.hello.get("jobs")

    def list_commands(self, plugin_id: str) -> Optional[list[Any]]:
        process = self._processes.get(plugin_id)
        if not process or not process.hello:
            return None
        return process.hello.get("commands")

    def describe_plugin(self, plugin_id: str) -> Optional[Dict[str, Any]]:
        process = self._processes.get(plugin_id)
        if not process or not process.hello:
            return None
        payload = dict(process.hello)
        payload["running"] = True
        payload["pid"] = process.process.pid if process.process else None
        return payload

    async def start_plugin(self, plugin_id: str) -> PluginProcess:
        self._ensure_auto_update_task()
        if plugin_id in self._processes:
            return self._processes[plugin_id]
        spec = self.resolve_spec(plugin_id)
        if not spec:
            raise RuntimeError(
                f"Plugin not available (installed or source): {plugin_id}"
            )
        process = PluginProcess(spec, hub=self.hub)
        await process.start()
        self._processes[plugin_id] = process
        return process

    async def stop_plugin(self, plugin_id: str) -> None:
        process = self._processes.pop(plugin_id, None)
        if not process:
            return
        await process.stop()

    async def shutdown(self, timeout: float = 5.0) -> None:
        """Stop all plugin processes and background tasks."""
        self._cancel_auto_update_task()
        if self._scheduler_task is not None:
            self._scheduler_task.cancel()
            self._scheduler_task = None
        if self._update_task is not None:
            self._update_task.cancel()
            self._update_task = None
        processes = list(self._processes.values())
        self._processes.clear()
        for process in processes:
            try:
                await process.stop(timeout=timeout)
            except Exception as exc:
                logger.warning(f"Failed to stop plugin {process.spec.plugin_id}: {exc}")

    async def invoke_command(
        self, plugin_id: str, command: str, args: Optional[Dict[str, Any]] = None
    ) -> Any:
        self._ensure_auto_update_task()
        process = await self.start_plugin(plugin_id)
        return await process.request(
            "plugin.command.invoke", {"name": command, "args": args or {}}
        )

    async def run_job(
        self, plugin_id: str, job_id: str, payload: Optional[Dict[str, Any]] = None
    ) -> Any:
        self._ensure_auto_update_task()
        process = await self.start_plugin(plugin_id)
        return await process.request(
            "plugin.jobs.run", {"job_id": job_id, "payload": payload or {}}
        )

    def install_git(
        self, plugin_id: str, url: str, ref: str, allow_reinstall: bool = False
    ) -> Any:
        return self.installer.install_git(plugin_id, url, ref, allow_reinstall)

    def enable_scheduler(self) -> None:
        self._ensure_auto_update_task()
        if self._scheduler_task is None:
            self._scheduler_task = asyncio.create_task(self._scheduler_loop())

    async def disable_scheduler(self) -> None:
        if self._scheduler_task is None:
            return
        self._scheduler_task.cancel()
        self._scheduler_task = None

    def configure_auto_updates(
        self, enabled: bool, interval: Optional[int] = None
    ) -> None:
        self._auto_update_enabled = enabled
        if interval is not None:
            self._auto_update_interval = interval
        if enabled:
            self._ensure_auto_update_task()
        else:
            self._cancel_auto_update_task()

    async def disable_auto_updates(self) -> None:
        self._auto_update_enabled = False
        self._cancel_auto_update_task()

    def _ensure_auto_update_task(self) -> None:
        if not self._auto_update_enabled or self._update_task is not None:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._update_task = loop.create_task(self._auto_update_loop())

    def _cancel_auto_update_task(self) -> None:
        if self._update_task is None:
            return
        self._update_task.cancel()
        self._update_task = None

    async def _auto_update_loop(self) -> None:
        while True:
            try:
                await self.update_plugins(respect_auto_update=True)
            except Exception as exc:
                logger.warning(f"Plugin auto-update tick failed: {exc}")
            await asyncio.sleep(self._auto_update_interval)

    async def _scheduler_loop(self) -> None:
        while True:
            try:
                await self._tick_jobs()
            except Exception as exc:
                logger.warning(f"Plugin scheduler tick failed: {exc}")
            await asyncio.sleep(1.0)

    async def _tick_jobs(self) -> None:
        if not self.hub:
            return
        schedule = self._load_schedule()
        now = datetime.now(timezone.utc).timestamp()
        for entry in schedule:
            plugin_id = entry["plugin_id"]
            job_id = entry["job_id"]
            interval = entry.get("interval_seconds", 60)
            last_run = entry.get("last_run", 0)
            if now - last_run < interval:
                continue
            entry["last_run"] = now
            self._save_schedule(schedule)
            try:
                await self.run_job(plugin_id, job_id, entry.get("payload"))
                self.hub.events.emit(
                    "plugin.job.completed",
                    {"plugin_id": plugin_id, "job_id": job_id},
                    source_component="plugin-runtime",
                    source_plugin=plugin_id,
                )
            except Exception as exc:
                self.hub.events.emit(
                    "plugin.job.failed",
                    {"plugin_id": plugin_id, "job_id": job_id, "error": str(exc)},
                    source_component="plugin-runtime",
                    source_plugin=plugin_id,
                    severity="error",
                )

    async def check_updates(
        self, plugin_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        return await asyncio.to_thread(self._check_updates_sync, plugin_id)

    async def update_plugins(
        self,
        plugin_id: Optional[str] = None,
        respect_auto_update: bool = False,
    ) -> List[Dict[str, Any]]:
        updates = await self.check_updates(plugin_id)
        results: List[Dict[str, Any]] = []
        for update in updates:
            if not update.get("update_available"):
                continue
            if respect_auto_update and not update.get("auto_update"):
                continue
            record = await asyncio.to_thread(
                self.installer.install_git,
                update["id"],
                update["url"],
                update["re"],
                True,
            )
            results.append(record.to_dict())
            await self._maybe_trigger_mimic_chimera(update["id"], update["url"])
        return results

    def _check_updates_sync(
        self, plugin_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        updates: List[Dict[str, Any]] = []
        catalog = self._get_repo_catalog()
        for entry in self.lock.load():
            if plugin_id and entry.get("id") != plugin_id:
                continue
            source = entry.get("source", {})
            if source.get("type") != "git":
                continue
            url = source.get("url")
            ref = source.get("re", "main")
            if not url:
                continue
            current_commit = source.get("commit")
            latest_commit = _resolve_git_commit(url, ref)
            update_available = bool(latest_commit and latest_commit != current_commit)
            catalog_entry = catalog.get(entry.get("id", ""))
            updates.append(
                {
                    "id": entry.get("id"),
                    "version": entry.get("version"),
                    "url": url,
                    "re": ref,
                    "current_commit": current_commit,
                    "latest_commit": latest_commit,
                    "update_available": update_available,
                    "auto_update": bool(catalog_entry and catalog_entry.auto_update),
                    "mimic_analysis": bool(
                        catalog_entry and catalog_entry.mimic_analysis
                    ),
                    "chimera_parents": (
                        list(catalog_entry.chimera_parents) if catalog_entry else []
                    ),
                }
            )
        return updates

    async def _maybe_trigger_mimic_chimera(self, plugin_id: str, url: str) -> None:
        if not self.hub:
            return
        entry = self._get_repo_catalog().get(plugin_id)
        if entry and entry.mimic_analysis and hasattr(self.hub, "mimic"):
            try:
                await self.hub.mimic.analyze_git_repo(url)
            except Exception as exc:
                logger.warning(f"Mimic analysis failed for {plugin_id}: {exc}")
        if entry and entry.chimera_parents and hasattr(self.hub, "chimera"):
            chimera_name = entry.chimera_name or f"{plugin_id}_chimera"
            try:
                await self.hub.chimera.synthesize_chimera(
                    name=chimera_name,
                    parent_plugin_ids=entry.chimera_parents,
                    mode=entry.chimera_mode,
                )
            except Exception as exc:
                logger.warning(f"Chimera synthesis failed for {plugin_id}: {exc}")

    def _schedule_repo_post_install(self, entry: PluginRepoEntry) -> None:
        if not self.hub:
            return
        if not (entry.mimic_analysis or entry.chimera_parents):
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        loop.create_task(self._maybe_trigger_mimic_chimera(entry.plugin_id, entry.url))

    def _load_schedule(self) -> list[Dict[str, Any]]:
        if not self.hub:
            return []
        key = "plugin:schedule:jobs"
        with self.hub.db.get_session() as session:
            data = ConfigRepository.get(session, key)
        if isinstance(data, list):
            return data
        return []

    def _save_schedule(self, schedule: list[Dict[str, Any]]) -> None:
        if not self.hub:
            return
        key = "plugin:schedule:jobs"
        with self.hub.db.get_session() as session:
            ConfigRepository.set(session, key, schedule, value_type="json")

    def add_scheduled_job(
        self,
        plugin_id: str,
        job_id: str,
        interval_seconds: int,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        schedule = self._load_schedule()
        for entry in schedule:
            if entry.get("plugin_id") == plugin_id and entry.get("job_id") == job_id:
                entry["interval_seconds"] = interval_seconds
                entry["payload"] = payload or {}
                self._save_schedule(schedule)
                return
        schedule.append(
            {
                "plugin_id": plugin_id,
                "job_id": job_id,
                "interval_seconds": interval_seconds,
                "payload": payload or {},
                "last_run": 0,
            }
        )
        self._save_schedule(schedule)


def _serialize_config_value(value: Any) -> Any:
    if isinstance(value, SecretStr):
        return "***"
    return value


def _serialize_config(data: Dict[str, Any]) -> Dict[str, Any]:
    return {key: _serialize_config_value(value) for key, value in data.items()}
