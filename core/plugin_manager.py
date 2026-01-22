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

from core.plugin_registry import PluginMeta, get_plugin_registry, safe_import_plugin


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
        for capability in manifest.get("capabilities", []):
            name = capability.get("name")
            version = capability.get("version", "0.0.0")
            if not name:
                continue
            provider = CapabilityProvider(
                plugin=plugin_name,
                version=version,
                contracts=capability.get("contracts", []),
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


class PluginManager:
    """
    Scaffolding for a capability-aware plugin lifecycle manager.
    This does not enforce contracts yet; it provides discovery and basic startup hooks.
    """

    def __init__(self, hub: Any):
        self.hub = hub
        self._registry: Dict[str, PluginRecord] = {}
        self._capabilities = CapabilityRegistry()
        self._hooks = self._build_hook_manager()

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

    def list_plugins(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": name,
                "path": str(record.meta.path),
                "enabled": record.meta.enabled,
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
            instance = self._instantiate_plugin(loaded)
            if instance is None:
                record.state = PluginState.UNSUPPORTED
                record.error = "No register() or entry point instance found"
                return None
            record.instance = instance
            record.state = PluginState.LOADED
            if self._hooks is not None:
                self._hooks.register(PluginHookAdapter(instance))

            # Auto-register in plugin mesh if available
            if hasattr(self.hub, "plugin_mesh"):
                try:
                    self.hub.plugin_mesh.register_plugin(
                        plugin_name=name, plugin_instance=instance
                    )
                except Exception as e:
                    logger.debug(f"Failed to register {name} in plugin mesh: {e}")

            return instance
        except Exception as exc:
            record.state = PluginState.FAILED
            record.error = str(exc)
            logger.warning(f"Plugin {name} failed to load: {exc}")
            return None

    def _instantiate_plugin(self, loaded: Any) -> Optional[Any]:
        factory = getattr(loaded, "register", None) or getattr(
            loaded, "register_plugin", None
        )
        if callable(factory):
            return factory(self.hub)
        if inspect.isclass(loaded):
            try:
                return loaded(self.hub)
            except TypeError:
                return loaded()
        if callable(loaded):
            try:
                return loaded(self.hub)
            except TypeError:
                return loaded()
        return loaded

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
