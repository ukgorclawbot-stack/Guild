from __future__ import annotations

import asyncio
import inspect
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from loguru import logger

from core.plugin_intelligence_mesh import PluginCapability
from core.plugin_manifest import get_hive_metadata


_EXCLUDED_METHODS = {
    "__init__",
    "setup",
    "shutdown",
    "get_info",
    "get_plugin_info",
    "get_capabilities",
    "register",
    "register_plugin",
    "create_plugin",
    "execute_capability",
    "commands",
    "_plugin_initialize",
    "_plugin_start",
    "_plugin_stop",
    "_execute_capability_impl",
}


@dataclass
class UniversalizationStats:
    operations_count: int = 0
    success_count: int = 0
    error_count: int = 0
    avg_response_time: float = 0.0


class UniversalizedPluginAdapter:
    """Wraps a legacy plugin instance with a unified capability interface."""

    def __init__(
        self,
        name: str,
        wrapped: Any,
        manifest: Dict[str, Any],
        hub: Optional[Any] = None,
    ) -> None:
        self.name = name
        self.hub = hub
        self.manifest = manifest
        self._wrapped = wrapped
        self._capability_map: Dict[str, str] = {}
        self._command_map: Dict[str, Callable[..., Any]] = {}
        self._stats = UniversalizationStats()
        self._build_capability_index()
        setattr(self, "_aas_universalized", True)

    def _build_capability_index(self) -> None:
        capabilities = _normalize_capabilities(
            self.manifest.get("capabilities") or []
        )
        for capability in capabilities:
            name = capability.get("name")
            if not name:
                continue
            normalized = _normalize_key(name)
            method_name = _capability_to_method_name(name)
            self._capability_map[normalized] = method_name

        commands = _safe_call(getattr(self._wrapped, "commands", None))
        if isinstance(commands, dict):
            for key, handler in commands.items():
                if callable(handler):
                    self._command_map[_normalize_key(key)] = handler

        for method in _discover_methods(self._wrapped):
            capability_name = _method_to_capability_name(method)
            normalized = _normalize_key(capability_name)
            self._capability_map.setdefault(normalized, method)

    async def setup(self) -> bool:
        return await _call_optional(self._wrapped, "setup")

    async def shutdown(self) -> bool:
        return await _call_optional(self._wrapped, "shutdown")

    def get_info(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": "universalized",
            "version": self.manifest.get("version", "0.0.0"),
            "wrapped_type": type(self._wrapped).__name__,
            "capabilities": [
                cap.get("name")
                for cap in _normalize_capabilities(
                    self.manifest.get("capabilities")
                )
            ],
        }

    def get_capabilities(self) -> List[PluginCapability]:
        capabilities = _normalize_capabilities(
            self.manifest.get("capabilities") or []
        )
        if not capabilities:
            capabilities = _infer_capabilities_from_instance(self._wrapped)
        result = []
        for cap in capabilities:
            name = cap.get("name")
            if not name:
                continue
            result.append(
                PluginCapability(
                    name=name,
                    description=cap.get("description", "") or "",
                    input_schema={"type": "any"},
                    output_schema={"type": "any"},
                    complexity_level=0.4,
                    tags=["universalized"],
                )
            )
        return result

    async def execute_capability(
        self,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
        step: Optional[int] = None,
    ) -> Any:
        start_time = datetime.now()
        self._stats.operations_count += 1
        try:
            result = await self._execute_capability_inner(
                data, context, workflow_id, step
            )
            self._stats.success_count += 1
            _update_avg_response(self._stats, start_time)
            return result
        except Exception as exc:
            self._stats.error_count += 1
            _update_avg_response(self._stats, start_time)
            logger.error(
                "Universalized capability execution failed for "
                f"{self.name}: {exc}"
            )
            raise

    async def _execute_capability_inner(
        self,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str],
        step: Optional[int],
    ) -> Any:
        capability_name = _resolve_capability_name(
            data, context, self.manifest
        )
        normalized = _normalize_key(capability_name)

        if hasattr(self._wrapped, "execute_capability"):
            result = self._wrapped.execute_capability(
                data,
                context,
                workflow_id=workflow_id,
                step=step,
            )
            return await _maybe_await(result)

        handler = self._command_map.get(normalized)
        if handler is not None:
            return await _maybe_await(
                _call_with_optional_args(handler, data, context)
            )

        method_name = self._capability_map.get(normalized)
        if method_name and hasattr(self._wrapped, method_name):
            method = getattr(self._wrapped, method_name)
            return await _maybe_await(
                _call_with_optional_args(
                    method, data, context, workflow_id=workflow_id, step=step
                )
            )

        action = None
        if isinstance(data, dict):
            action = data.get("action")
        if action:
            action_method = _capability_to_method_name(str(action))
            if hasattr(self._wrapped, action_method):
                method = getattr(self._wrapped, action_method)
                return await _maybe_await(
                    _call_with_optional_args(
                        method,
                        data,
                        context,
                        workflow_id=workflow_id,
                        step=step,
                    )
                )

        raise ValueError(
            "No handler found for capability "
            f"'{capability_name}' in {self.name}"
        )

    def on_event(self, envelope: Any) -> Any:
        handler = getattr(self._wrapped, "on_event", None)
        if callable(handler):
            return handler(envelope)
        return None

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "wrapped": type(self._wrapped).__name__,
            "stats": {
                "operations": self._stats.operations_count,
                "success": self._stats.success_count,
                "errors": self._stats.error_count,
                "avg_response_time": self._stats.avg_response_time,
            },
        }

    def __getattr__(self, item: str) -> Any:
        return getattr(self._wrapped, item)


class UniversalizationService:
    """Service that wraps plugins to provide a unified interface."""

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self._wrapped: Dict[str, UniversalizedPluginAdapter] = {}

    def wrap_plugin(
        self,
        name: str,
        instance: Any,
        manifest: Optional[Dict[str, Any]] = None,
    ) -> Any:
        if instance is None:
            return instance

        already_universalized = getattr(instance, "_aas_universalized", False)
        is_unified = _is_unified_plugin(instance)
        normalized_manifest = _build_manifest(
            name=name,
            instance=instance,
            manifest=manifest,
            universalized=already_universalized or not is_unified,
        )

        if already_universalized or is_unified:
            self._register_module_component(
                name=name, instance=instance, manifest=normalized_manifest
            )
            return instance

        adapter = UniversalizedPluginAdapter(
            name=name,
            wrapped=instance,
            manifest=normalized_manifest,
            hub=self.hub,
        )
        self._wrapped[name] = adapter
        self._register_module_component(
            name=name, instance=adapter, manifest=normalized_manifest
        )
        logger.info(f"🧵 Universalized plugin: {name}")
        return adapter

    def preview_manifest(
        self,
        name: str,
        instance: Any,
        manifest: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return _build_manifest(name=name, instance=instance, manifest=manifest)

    def _register_module_component(
        self,
        *,
        name: str,
        instance: Any,
        manifest: Dict[str, Any],
    ) -> None:
        if not self.hub or not hasattr(self.hub, "module_hives"):
            return
        module_name = _resolve_module_name(name, instance, manifest)
        try:
            hive = self.hub.module_hives.get_or_create(module_name)
            hive.register_component(
                component_id=name,
                instance=instance,
                capabilities=_extract_component_capabilities(
                    instance, manifest
                ),
                kind="plugin",
                metadata={
                    "manifest": manifest,
                    "universalized": getattr(instance, "_aas_universalized", False),
                },
            )
        except Exception as exc:
            logger.debug(
                f"Module hive registration failed for {name}: {exc}"
            )

    def status(self) -> Dict[str, Any]:
        return {
            "wrapped_plugins": list(self._wrapped.keys()),
            "wrapped_count": len(self._wrapped),
        }


def _is_unified_plugin(instance: Any) -> bool:
    try:
        from core.unified_plugin_system import UnifiedPluginBase

        if isinstance(instance, UnifiedPluginBase):
            return True
    except Exception:
        pass
    try:
        from core.intelligent_plugin_base import IntelligentPluginBase

        if isinstance(instance, IntelligentPluginBase):
            return True
    except Exception:
        pass
    return False


def _normalize_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def _capability_to_method_name(name: str) -> str:
    return _normalize_key(name)


def _method_to_capability_name(method: str) -> str:
    return method.replace("_", " ").strip().title()


def _normalize_capabilities(raw: Any) -> List[Dict[str, Any]]:
    if not raw:
        return []
    if isinstance(raw, list):
        normalized: List[Dict[str, Any]] = []
        for entry in raw:
            if isinstance(entry, dict):
                name = (entry.get("name") or "").strip()
                if not name:
                    continue
                normalized.append(
                    {
                        "name": name,
                        "version": entry.get("version", "0.0.0"),
                        "description": entry.get("description", ""),
                        "contracts": entry.get("contracts", []),
                    }
                )
            else:
                name = str(entry).strip()
                if name:
                    normalized.append(
                        {
                            "name": name,
                            "version": "0.0.0",
                            "description": "",
                            "contracts": [],
                        }
                    )
        return normalized
    return []


def _infer_capabilities_from_instance(instance: Any) -> List[Dict[str, Any]]:
    if hasattr(instance, "capabilities"):
        raw = getattr(instance, "capabilities")
        if isinstance(raw, list):
            return _normalize_capabilities(raw)
    inferred = []
    for method in _discover_methods(instance):
        inferred.append(
            {
                "name": _method_to_capability_name(method),
                "version": "0.0.0",
                "description": "",
                "contracts": [],
            }
        )
    return inferred


def _discover_methods(instance: Any) -> List[str]:
    methods = []
    for name, member in inspect.getmembers(instance):
        if name.startswith("_"):
            continue
        if name in _EXCLUDED_METHODS:
            continue
        if callable(member):
            methods.append(name)
    return methods


def _build_manifest(
    name: str,
    instance: Any,
    manifest: Optional[Dict[str, Any]],
    *,
    universalized: bool = True,
) -> Dict[str, Any]:
    if manifest:
        return manifest
    capabilities = _infer_capabilities_from_instance(instance)
    extensions: Dict[str, Any] = {}
    if universalized:
        extensions["universalized"] = True
    return {
        "schemaName": "PluginManifest",
        "schemaVersion": "1.0.0",
        "name": name,
        "version": getattr(instance, "version", "0.0.0"),
        "description": getattr(instance, "description", ""),
        "entry": "plugin.py",
        "type": "plugin",
        "enabled": True,
        "capabilities": capabilities,
        "extensions": extensions,
    }


def _resolve_module_name(
    name: str, instance: Any, manifest: Dict[str, Any]
) -> str:
    hive_meta = get_hive_metadata(manifest or {})
    module = hive_meta.get("hive") or hive_meta.get("module")
    if not module:
        extensions = manifest.get("extensions") or {}
        module = (
            manifest.get("module")
            or extensions.get("module")
            or extensions.get("hive_module")
            or extensions.get("module_hive")
        )
        if not module and isinstance(extensions, dict):
            aas_ext = extensions.get("aas")
            if isinstance(aas_ext, dict):
                module = aas_ext.get("hive") or aas_ext.get("module")
    if not module:
        module = (
            getattr(instance, "hive_module", None)
            or getattr(instance, "module", None)
            or getattr(instance, "module_name", None)
        )
    if not module:
        module_type = manifest.get("type")
        if module_type and module_type != "plugin":
            module = module_type
    if not module:
        module = "aas"
    return str(module)


def _extract_component_capabilities(
    instance: Any, manifest: Dict[str, Any]
) -> List[Any]:
    if hasattr(instance, "get_capabilities"):
        try:
            capabilities = instance.get_capabilities()
            if isinstance(capabilities, list):
                return capabilities
        except Exception:
            pass
    normalized = _normalize_capabilities(manifest.get("capabilities") or [])
    if normalized:
        return normalized
    return _infer_capabilities_from_instance(instance)


def _resolve_capability_name(
    data: Any, context: Dict[str, Any], manifest: Dict[str, Any]
) -> str:
    for key in ("capability", "capability_name"):
        value = context.get(key)
        if value:
            return str(value)
    if isinstance(data, dict):
        for key in ("capability", "capability_name"):
            value = data.get(key)
            if value:
                return str(value)
    capabilities = _normalize_capabilities(manifest.get("capabilities") or [])
    if capabilities:
        return capabilities[0].get("name") or "General"
    return "General"


def _safe_call(func: Optional[Callable[..., Any]]) -> Any:
    if callable(func):
        try:
            return func()
        except TypeError:
            return None
    return None


def _call_with_optional_args(
    func: Callable[..., Any],
    data: Any,
    context: Dict[str, Any],
    workflow_id: Optional[str] = None,
    step: Optional[int] = None,
) -> Any:
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        signature = None

    if signature:
        kwargs: Dict[str, Any] = {}
        params = signature.parameters
        if "data" in params:
            kwargs["data"] = data
        if "context" in params:
            kwargs["context"] = context
        if "workflow_id" in params:
            kwargs["workflow_id"] = workflow_id
        if "step" in params:
            kwargs["step"] = step
        if "payload" in params and "data" not in kwargs:
            kwargs["payload"] = data
        if "request" in params and "data" not in kwargs:
            kwargs["request"] = data
        if kwargs:
            return func(**kwargs)

    try:
        return func(data, context)
    except TypeError:
        try:
            return func(data)
        except TypeError:
            return func()


async def _call_optional(instance: Any, name: str) -> bool:
    method = getattr(instance, name, None)
    if method is None:
        return True
    try:
        result = method()
        return await _maybe_await(result)
    except Exception as exc:
        logger.warning(f"Universalized {name} failed: {exc}")
        return False


async def _maybe_await(value: Any) -> Any:
    if asyncio.iscoroutine(value):
        return await value
    return value


def _update_avg_response(
    stats: UniversalizationStats,
    start_time: datetime,
) -> None:
    duration = (datetime.now() - start_time).total_seconds()
    operations = stats.operations_count
    if operations <= 0:
        stats.avg_response_time = duration
        return
    stats.avg_response_time = (
        stats.avg_response_time * (operations - 1) + duration
    ) / operations
