from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

try:
    import pluggy
except ImportError:  # pragma: no cover - dependency is expected in production
    pluggy = None

from core.plugin_hooks import AASHookSpec, hookimpl
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)

from core.plugin_registry import PluginMeta, get_plugin_registry, safe_import_plugin
from core.plugin_manifest import get_hive_metadata


class PluginState(Enum):
    DISCOVERED = "discovered"
    LOADED = "loaded"
    RUNNING = "running"
    DEGRADED = "degraded"
    STOPPED = "stopped"
    FAILED = "failed"
    UNSUPPORTED = "unsupported"


@dataclass
class CapabilityProvider:
    plugin: str
    version: str
    contracts: List[Dict[str, Any]] = field(default_factory=list)


class CapabilityRegistry:
    def __init__(self) -> None:
        self._providers: Dict[str, List[CapabilityProvider]] = {}

    def register_from_manifest(
        self, plugin_name: str, manifest: Dict[str, Any]
    ) -> None:
        hive_meta = get_hive_metadata(manifest or {})
        visibility = str(hive_meta.get("visibility") or "global").lower()
        if visibility not in {"global", "public"}:
            return
        exports = hive_meta.get("exports") or []
        if not isinstance(exports, list):
            exports = [str(exports)]
        export_set = {str(item) for item in exports if item}
        for capability in manifest.get("capabilities", []):
            if isinstance(capability, str):
                name = capability
                version = "0.0.0"
                contracts: List[Dict[str, Any]] = []
            elif isinstance(capability, dict):
                name = capability.get("name")
                version = capability.get("version", "0.0.0")
                contracts = capability.get("contracts", [])
            else:
                continue
            if not name:
                continue
            if export_set and name not in export_set:
                continue
            provider = CapabilityProvider(
                plugin=plugin_name,
                version=version,
                contracts=contracts,
            )
            self._providers.setdefault(name, []).append(provider)

    def get_providers(self, name: str) -> List[CapabilityProvider]:
        return list(self._providers.get(name, []))

    def summary(self) -> Dict[str, List[Dict[str, Any]]]:
        return {
            name: [
                {"plugin": p.plugin, "version": p.version, "contracts": p.contracts}
                for p in providers
            ]
            for name, providers in self._providers.items()
        }


@dataclass
class PluginRecord:
    meta: PluginMeta
    manifest: Optional[Dict[str, Any]] = None
    instance: Optional[Any] = None
    state: PluginState = PluginState.DISCOVERED
    error: Optional[str] = None


class PluginManager(LifecycleStateMixin):
    """
    Scaffolding for a capability-aware plugin lifecycle manager.
    This does not enforce contracts yet; it provides discovery and basic startup hooks.
    """

    def __init__(self, hub: Any):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.hub = hub
        self._registry: Dict[str, PluginRecord] = {}
        self._capabilities = CapabilityRegistry()
        self._hooks = self._build_hook_manager()
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        state_counts: Dict[PluginState, int] = {state: 0 for state in PluginState}
        for record in self._registry.values():
            state_counts[record.state] += 1

        failed_count = state_counts.get(PluginState.FAILED, 0)
        degraded_count = state_counts.get(PluginState.DEGRADED, 0)
        unsupported_count = state_counts.get(PluginState.UNSUPPORTED, 0)
        health_status = (
            HealthStatus.UNHEALTHY
            if failed_count > 0
            else HealthStatus.DEGRADED
            if degraded_count > 0 or unsupported_count > 0
            else HealthStatus.HEALTHY
        )

        payload = (
            StatusPayloadBuilder(service_name="PluginManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("discovered_plugins", len(self._registry))
            .with_metric("capability_names", len(self._capabilities.summary()))
            .with_metric("running_plugins", state_counts.get(PluginState.RUNNING, 0))
            .with_metric("failed_plugins", failed_count)
            .with_metric("degraded_plugins", degraded_count)
            .build()
        )
        payload["type"] = "PluginManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        failed_count = sum(
            1 for record in self._registry.values() if record.state == PluginState.FAILED
        )
        checks = {
            "registry_accessible": isinstance(self._registry, dict),
            "capability_registry_accessible": self._capabilities is not None,
            "hook_manager_ready": self._hooks is None or pluggy is not None,
            "no_failed_plugins": failed_count == 0,
        }
        is_healthy = (
            checks["registry_accessible"]
            and checks["capability_registry_accessible"]
            and checks["hook_manager_ready"]
        )
        status = HealthStatus.HEALTHY if failed_count == 0 else HealthStatus.DEGRADED
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"PluginManager healthy with {len(self._registry)} discovered plugin(s)",
            checks=checks,
        )

    def _build_hook_manager(self):
        if pluggy is None:
            return None
        manager = pluggy.PluginManager("aas")
        manager.add_hookspecs(AASHookSpec)
        return manager

    @property
    def capabilities(self) -> CapabilityRegistry:
        return self._capabilities

    def discover(self) -> List[PluginRecord]:
        self._registry.clear()
        plugins = get_plugin_registry()
        for meta in plugins:
            record = PluginRecord(meta=meta)
            record.manifest = self._load_manifest(meta)
            if record.manifest:
                self._capabilities.register_from_manifest(meta.name, record.manifest)
            self._registry[meta.name] = record
        return list(self._registry.values())

    def ensure_discovered(self) -> None:
        """Ensure manifests have been discovered.

        This is safe under runtime-only policy because it does not import plugin
        code; it only reads manifests and registers capability providers.
        """

        if not self._registry:
            self.discover()

    def list_plugins(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": name,
                "path": str(record.meta.path),
                "enabled": record.meta.enabled,
                "hive": record.meta.hive,
                "visibility": record.meta.visibility,
                "state": record.state.value,
                "error": record.error,
            }
            for name, record in self._registry.items()
        ]

    def get_plugin(self, name: str) -> Optional[Any]:
        record = self._registry.get(name)
        if record:
            return record.instance
        return None

    async def start_all(self) -> None:
        if not self._registry:
            self.discover()
        for name in list(self._registry.keys()):
            await self.start_plugin(name)

    async def start_plugin(self, name: str) -> Optional[Any]:
        config = getattr(self.hub, "config", None)
        policy = (
            getattr(config, "plugin_execution_policy", "runtime_prefer")
            if config
            else "runtime_prefer"
        )
        if str(policy).strip().lower() == "runtime_only":
            raise RuntimeError(
                f"In-process plugin startup disabled by policy (plugin={name})"
            )
        record = self._registry.get(name)
        if not record:
            logger.warning(f"Plugin not discovered: {name}")
            return None
        if record.instance is None:
            self.load_plugin(name)
        if record.instance is None:
            return None

        try:
            setup_result = await self._run_setup_hooks(record.instance)
            if setup_result is False:
                record.state = PluginState.DEGRADED
            else:
                record.state = PluginState.RUNNING
        except Exception as exc:
            record.state = PluginState.FAILED
            record.error = str(exc)
            logger.warning(f"Plugin {name} failed to start: {exc}")
        return record.instance

    async def stop_plugin(self, name: str) -> bool:
        record = self._registry.get(name)
        if not record or not record.instance:
            return False
        try:
            await self._run_shutdown_hooks(record.instance)
            record.state = PluginState.STOPPED
            return True
        except Exception as exc:
            record.state = PluginState.FAILED
            record.error = str(exc)
            logger.warning(f"Plugin {name} failed to stop: {exc}")
            return False

    async def stop_all(self) -> None:
        if not self._registry:
            return
        for name in list(self._registry.keys()):
            await self.stop_plugin(name)

    def load_plugin(self, name: str) -> Optional[Any]:
        config = getattr(self.hub, "config", None)
        policy = (
            getattr(config, "plugin_execution_policy", "runtime_prefer")
            if config
            else "runtime_prefer"
        )
        if str(policy).strip().lower() == "runtime_only":
            raise RuntimeError(
                f"In-process plugin loading disabled by policy (plugin={name})"
            )
        record = self._registry.get(name)
        if not record:
            logger.warning(f"Plugin not discovered: {name}")
            return None
        loaded = safe_import_plugin(record.meta)
        if not loaded:
            record.state = PluginState.FAILED
            record.error = "Import failed"
            return None

        try:
            instance = self._instantiate_plugin(loaded, record.manifest)
            if instance is None:
                record.state = PluginState.UNSUPPORTED
                record.error = "No register() or entry point instance found"
                return None
            if hasattr(self.hub, "universalizer") and self.hub.universalizer:
                instance = self.hub.universalizer.wrap_plugin(
                    name, instance, record.manifest
                )
            record.instance = instance
            record.state = PluginState.LOADED
            if self._hooks is not None:
                self._hooks.register(PluginHookAdapter(instance))

            # Auto-register in plugin mesh if available
            if hasattr(self.hub, "plugin_mesh"):
                try:
                    hive_meta = get_hive_metadata(record.manifest or {})
                    visibility = str(
                        hive_meta.get("visibility")
                        or record.meta.visibility
                        or "global"
                    ).lower()
                    if visibility in {"global", "public"}:
                        self.hub.plugin_mesh.register_plugin(
                            plugin_name=name, plugin_instance=instance
                        )
                except Exception as e:
                    logger.debug(f"Failed to register {name} in plugin mesh: {e}")

            self._maybe_register_module_kernel(record, instance)

            return instance
        except Exception as exc:
            record.state = PluginState.FAILED
            record.error = str(exc)
            logger.warning(f"Plugin {name} failed to load: {exc}")
            return None

    def _instantiate_plugin(
        self, loaded: Any, manifest: Optional[Dict[str, Any]] = None
    ) -> Optional[Any]:
        factory = getattr(loaded, "register", None) or getattr(
            loaded, "register_plugin", None
        )
        if callable(factory):
            return self._call_with_optional_args(factory, manifest)

        create_plugin = getattr(loaded, "create_plugin", None)
        if callable(create_plugin):
            return self._call_with_optional_args(create_plugin, manifest)

        plugin_class = getattr(loaded, "Plugin", None)
        if inspect.isclass(plugin_class):
            return self._call_with_optional_args(plugin_class, manifest)

        if inspect.isclass(loaded):
            return self._call_with_optional_args(loaded, manifest)

        if callable(loaded):
            return self._call_with_optional_args(loaded, manifest)
        return loaded

    def _maybe_register_module_kernel(
        self, record: PluginRecord, instance: Any
    ) -> None:
        if not hasattr(self.hub, "module_hives"):
            return
        manifest = record.manifest or {}
        hive_meta = get_hive_metadata(manifest)
        kernel_flag = hive_meta.get("kernel")
        if not kernel_flag:
            return

        module_name = str(hive_meta.get("hive") or record.meta.hive or "aas")
        if isinstance(kernel_flag, str):
            normalized = kernel_flag.strip().lower()
            if normalized and normalized not in {"true", "yes", "1", "self"}:
                module_name = kernel_flag

        try:
            self.hub.module_hives.register_kernel(module_name, instance)
        except Exception as exc:
            logger.debug(
                f"Module hive kernel registration failed for {record.meta.name}: {exc}"
            )

    def _call_with_optional_args(
        self, factory: Any, manifest: Optional[Dict[str, Any]]
    ) -> Any:
        try:
            signature = inspect.signature(factory)
        except (TypeError, ValueError):
            signature = None

        if signature:
            params = signature.parameters
            kwargs = {}
            if "hub" in params:
                kwargs["hub"] = self.hub
            if "manifest" in params:
                kwargs["manifest"] = manifest
            if kwargs:
                return factory(**kwargs)

        try:
            return factory(self.hub)
        except TypeError:
            if manifest is not None:
                try:
                    return factory(manifest)
                except TypeError:
                    return factory()
            return factory()

    def _load_manifest(self, meta: PluginMeta) -> Optional[Dict[str, Any]]:
        from core.plugin_manifest import load_manifest

        try:
            return load_manifest(meta.path)
        except Exception as exc:
            logger.warning(f"Failed to read manifest for {meta.path}: {exc}")
            return None

    @staticmethod
    def _resolve_manifest_path(path: Path) -> Optional[Path]:
        if path.is_dir():
            return path / "aas-plugin.json"
        if path.suffix == ".py":
            return path.parent / "aas-plugin.json"
        return None

    @staticmethod
    async def _call_hook(instance: Any, hook_name: str) -> Any:
        hook = getattr(instance, hook_name, None)
        if hook is None:
            return True
        result = hook()
        if asyncio.iscoroutine(result):
            return await result
        return result

    async def _run_setup_hooks(self, instance: Any) -> Any:
        if self._hooks is None:
            return await self._call_hook(instance, "setup")
        results = self._hooks.hook.plugin_setup(plugin=instance, hub=self.hub)
        return await self._await_hook_results(results)

    async def _run_shutdown_hooks(self, instance: Any) -> Any:
        if self._hooks is None:
            return await self._call_hook(instance, "shutdown")
        results = self._hooks.hook.plugin_shutdown(plugin=instance, hub=self.hub)
        await self._await_hook_results(results)
        return True

    async def _await_hook_results(self, results: List[Any]) -> Any:
        final = True
        for result in results:
            if asyncio.iscoroutine(result):
                result = await result
            if result is False:
                final = False
        return final


class PluginHookAdapter:
    def __init__(self, plugin: Any):
        self._plugin = plugin

    @hookimpl
    def plugin_setup(self, plugin: Any, hub: Any):
        if plugin is not self._plugin:
            return True
        hook = getattr(plugin, "setup", None)
        if hook is None:
            return True
        return hook()

    @hookimpl
    def plugin_shutdown(self, plugin: Any, hub: Any):
        if plugin is not self._plugin:
            return True
        hook = getattr(plugin, "shutdown", None)
        if hook is None:
            return True
        return hook()

    @hookimpl
    def on_event(self, envelope: Any):
        handler = getattr(self._plugin, "on_event", None)
        if handler is None:
            return None
        return handler(envelope)
