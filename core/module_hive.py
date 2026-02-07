from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import inspect
from typing import Any, Dict, List, Optional

from loguru import logger

from core.plugin_intelligence_mesh import (
    PluginCapability,
    PluginIntelligenceMesh,
)


@dataclass
class SwarmPolicy:
    """Control how aggressively module hives network and collaborate."""

    aggressive: bool = True
    broadcast_on_miss: bool = True
    prefer_local: bool = True
    max_collaboration_fanout: int = 5
    invoke_timeout_sec: Optional[float] = None
    max_parallel_invocations: int = 5


@dataclass
class HiveComponent:
    """Represents a component inside a module hive."""

    component_id: str
    instance: Any
    capabilities: List[PluginCapability]
    kind: str = "plugin"
    metadata: Dict[str, Any] = field(default_factory=dict)
    success_rate: float = 0.8
    avg_response_time: float = 0.0  # seconds
    last_seen: datetime = field(default_factory=datetime.now)


@dataclass
class HiveDiscoveryResult:
    """Result of a capability discovery across module hives."""

    module: str
    component_id: str
    capability: str
    score: float
    component: HiveComponent


class ModuleHive:
    """Module-scoped hive with a kernel + plugin swarm relationship."""

    def __init__(
        self,
        name: str,
        *,
        hub: Optional[Any] = None,
        kernel: Optional[Any] = None,
        swarm_policy: Optional[SwarmPolicy] = None,
    ) -> None:
        self.name = name
        self.hub = hub
        self.kernel = kernel
        self.swarm_policy = swarm_policy or SwarmPolicy()
        self.local_mesh = PluginIntelligenceMesh(hub=hub)
        self.components: Dict[str, HiveComponent] = {}
        self.capability_index: Dict[str, List[str]] = {}
        self._global_mesh_registered = False
        self._global_capability_signature: set[str] = set()

        logger.info(f"🐝 Module hive initialized: {self.name}")

    def register_kernel(
        self,
        kernel_instance: Any,
        *,
        component_id: str = "kernel",
        capabilities: Optional[List[PluginCapability]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Register a kernel (core) component for this module hive."""
        self.kernel = kernel_instance
        return self.register_component(
            component_id=component_id,
            instance=kernel_instance,
            capabilities=capabilities,
            kind="kernel",
            metadata=metadata or {"kernel": True},
        )

    def register_component(
        self,
        component_id: str,
        instance: Any,
        *,
        capabilities: Optional[List[PluginCapability]] = None,
        kind: str = "plugin",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Register a component into the module hive swarm."""
        if instance is None:
            return False

        normalized_caps = self._normalize_capabilities(
            capabilities or self._infer_capabilities(instance)
        )
        component = HiveComponent(
            component_id=component_id,
            instance=instance,
            capabilities=normalized_caps,
            kind=kind,
            metadata=metadata or {},
            last_seen=datetime.now(),
        )
        self.components[component_id] = component
        self._rebuild_capability_index()
        self._register_local_mesh(component_id, instance, normalized_caps)
        self._sync_global_mesh()
        self._emit_swarm_event(
            "module.hive.component.registered",
            {
                "module": self.name,
                "component_id": component_id,
                "kind": kind,
                "capabilities": [cap.name for cap in normalized_caps],
            },
        )
        return True

    def set_swarm_policy(self, policy: SwarmPolicy) -> None:
        """Replace the swarm policy for this hive at runtime."""
        self.swarm_policy = policy

    def update_swarm_policy(self, **overrides: Any) -> SwarmPolicy:
        """Update swarm policy fields for this hive at runtime."""
        for field_name in self.swarm_policy.__dataclass_fields__:
            if field_name in overrides:
                setattr(self.swarm_policy, field_name, overrides[field_name])
        return self.swarm_policy

    def get_capabilities(self) -> List[PluginCapability]:
        """Aggregate capabilities across all components in this hive."""
        aggregated: Dict[str, PluginCapability] = {}
        for component_id, component in self.components.items():
            for cap in component.capabilities:
                if cap.name not in aggregated:
                    aggregated[cap.name] = self._clone_capability(
                        cap,
                        extra_tags=[
                            f"module:{self.name}",
                            f"component:{component_id}",
                        ],
                    )
                else:
                    existing = aggregated[cap.name]
                    existing.tags = sorted(
                        set(
                            existing.tags
                            + cap.tags
                            + [f"module:{self.name}", f"component:{component_id}"]
                        )
                    )
        return list(aggregated.values())

    def handle_capability_request(
        self,
        *,
        request_id: str,
        requesting_plugin: str,
        capability: str,
        context: Dict[str, Any],
    ) -> Any:
        """Respond to collaboration requests on behalf of this hive."""
        component = self.resolve_component(capability)
        if component is None:
            return False

        response = {
            "accepted": True,
            "module": self.name,
            "component_id": component.component_id,
            "capability": capability,
            "request_id": request_id,
            "requesting_plugin": requesting_plugin,
        }
        self._emit_swarm_event(
            "module.hive.collaboration.accepted",
            {
                "module": self.name,
                "component_id": component.component_id,
                "capability": capability,
                "request_id": request_id,
                "requesting_plugin": requesting_plugin,
            },
        )
        return response

    async def invoke_capability(
        self,
        capability: str,
        args: Optional[Dict[str, Any]] = None,
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Invoke a capability against the best local component."""
        args = args or {}
        component = self.resolve_component(capability)
        if component is None:
            raise RuntimeError(
                f"Capability missing in module hive {self.name}: {capability}"
            )
        instance = component.instance
        if hasattr(instance, "execute_capability"):
            payload = args if args is not None else {}
            ctx = context or {"capability": capability}
            result = instance.execute_capability(payload, ctx)
            return await _maybe_await(result)

        commands = _collect_commands(instance)
        handler = commands.get(capability)
        if handler is None:
            raise RuntimeError(
                f"Capability handler missing in module hive {self.name}: {capability}"
            )
        try:
            return await _maybe_await(handler(**args))
        except TypeError:
            return await _maybe_await(handler(args))

    def on_mesh_event(self, event: Dict[str, Any]) -> None:
        """Propagate global mesh events to local hive components."""
        for component in self.components.values():
            handler = getattr(component.instance, "on_mesh_event", None)
            if not callable(handler):
                continue
            try:
                handler(event)
            except Exception as exc:
                logger.debug(
                    f"Module hive {self.name} failed to relay mesh event to "
                    f"{component.component_id}: {exc}"
                )

    def discover_components_for_capability(
        self, capability: str
    ) -> List[HiveComponent]:
        """Return components that can satisfy a capability."""
        component_ids = self.capability_index.get(capability, [])
        candidates = [
            self.components[cid]
            for cid in component_ids
            if cid in self.components
        ]
        candidates.sort(
            key=lambda c: (c.success_rate, -c.avg_response_time), reverse=True
        )
        return candidates

    def resolve_component(self, capability: str) -> Optional[HiveComponent]:
        """Resolve the best local component for the requested capability."""
        candidates = self.discover_components_for_capability(capability)
        return candidates[0] if candidates else None

    def status(self) -> Dict[str, Any]:
        return {
            "module": self.name,
            "component_count": len(self.components),
            "capabilities": sorted(self.capability_index.keys()),
            "kernel": bool(self.kernel),
        }

    def _register_local_mesh(
        self,
        component_id: str,
        instance: Any,
        capabilities: List[PluginCapability],
    ) -> None:
        try:
            self.local_mesh.register_plugin(
                plugin_name=component_id,
                plugin_instance=instance,
                capabilities=capabilities,
            )
        except Exception as exc:
            logger.debug(
                f"Module hive {self.name} failed to register local mesh "
                f"component {component_id}: {exc}"
            )

    def _sync_global_mesh(self) -> None:
        if not self.hub or not hasattr(self.hub, "plugin_mesh"):
            return

        capabilities = self.get_capabilities()
        capability_signature = {cap.name for cap in capabilities}
        if self._global_mesh_registered and capability_signature == self._global_capability_signature:
            return

        mesh_name = f"hive:{self.name}"
        try:
            self.hub.plugin_mesh.register_plugin(
                plugin_name=mesh_name,
                plugin_instance=self,
                capabilities=capabilities,
            )
            self._global_mesh_registered = True
            self._global_capability_signature = capability_signature
            logger.info(f"🔗 Module hive {self.name} linked into global mesh")
        except Exception as exc:
            logger.debug(
                f"Module hive {self.name} failed to register in global mesh: {exc}"
            )

    def _emit_swarm_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        if not self.hub or not hasattr(self.hub, "events"):
            return
        try:
            self.hub.events.emit(
                event_type,
                payload,
                source_component=f"module-hive:{self.name}",
            )
        except Exception as exc:
            logger.debug(
                f"Module hive {self.name} failed to emit swarm event {event_type}: {exc}"
            )

    def _rebuild_capability_index(self) -> None:
        index: Dict[str, List[str]] = {}
        for component_id, component in self.components.items():
            for cap in component.capabilities:
                index.setdefault(cap.name, []).append(component_id)
        self.capability_index = index

    def _infer_capabilities(self, instance: Any) -> List[PluginCapability]:
        if hasattr(instance, "get_capabilities"):
            try:
                provided = instance.get_capabilities()
                if isinstance(provided, list):
                    return self._normalize_capabilities(provided)
            except Exception as exc:
                logger.debug(
                    f"Module hive {self.name} failed to read capabilities: {exc}"
                )
        return self.local_mesh._auto_discover_capabilities(instance)

    @staticmethod
    def _normalize_capabilities(
        capabilities: List[Any],
    ) -> List[PluginCapability]:
        normalized: List[PluginCapability] = []
        for item in capabilities:
            if isinstance(item, PluginCapability):
                normalized.append(item)
                continue
            if isinstance(item, dict):
                name = (item.get("name") or "").strip()
                if not name:
                    continue
                normalized.append(
                    PluginCapability(
                        name=name,
                        description=item.get("description", "") or "",
                        input_schema=item.get("input_schema", {"type": "any"}),
                        output_schema=item.get("output_schema", {"type": "any"}),
                        complexity_level=item.get("complexity_level", 0.4),
                        dependencies=item.get("dependencies", []) or [],
                        tags=item.get("tags", []) or [],
                    )
                )
                continue
            name = str(item).strip()
            if name:
                normalized.append(
                    PluginCapability(
                        name=name,
                        description="",
                        input_schema={"type": "any"},
                        output_schema={"type": "any"},
                        complexity_level=0.4,
                        tags=["auto_discovered"],
                    )
                )
        return normalized

    @staticmethod
    def _clone_capability(
        capability: PluginCapability, *, extra_tags: Optional[List[str]] = None
    ) -> PluginCapability:
        tags = list(capability.tags)
        if extra_tags:
            tags.extend(extra_tags)
        return PluginCapability(
            name=capability.name,
            description=capability.description,
            input_schema=capability.input_schema,
            output_schema=capability.output_schema,
            complexity_level=capability.complexity_level,
            estimated_duration=capability.estimated_duration,
            dependencies=list(capability.dependencies),
            tags=sorted(set(tags)),
        )


class ModuleHiveRegistry:
    """Registry coordinating module hives into a swarm network."""

    def __init__(
        self,
        *,
        hub: Optional[Any] = None,
        swarm_policy: Optional[SwarmPolicy] = None,
    ) -> None:
        self.hub = hub
        self.swarm_policy = swarm_policy or SwarmPolicy()
        self.hives: Dict[str, ModuleHive] = {}

    def get_or_create(
        self,
        name: str,
        *,
        kernel: Optional[Any] = None,
        swarm_policy: Optional[SwarmPolicy] = None,
    ) -> ModuleHive:
        hive = self.hives.get(name)
        if hive is None:
            hive = ModuleHive(
                name=name,
                hub=self.hub,
                kernel=kernel,
                swarm_policy=swarm_policy or self.swarm_policy,
            )
            self.hives[name] = hive
        elif kernel is not None and hive.kernel is None:
            hive.kernel = kernel
        return hive

    def set_hive_policy(self, name: str, policy: SwarmPolicy) -> SwarmPolicy:
        """Replace the swarm policy for a hive at runtime."""
        hive = self.get_or_create(name)
        hive.set_swarm_policy(policy)
        return hive.swarm_policy

    def update_hive_policy(self, name: str, **overrides: Any) -> SwarmPolicy:
        """Update swarm policy fields for a hive at runtime."""
        hive = self.get_or_create(name)
        return hive.update_swarm_policy(**overrides)

    def register_kernel(self, name: str, kernel_instance: Any) -> ModuleHive:
        hive = self.get_or_create(name, kernel=kernel_instance)
        hive.register_kernel(kernel_instance)
        return hive

    def discover(self, capability: str) -> List[HiveDiscoveryResult]:
        results: List[HiveDiscoveryResult] = []
        for hive_name, hive in self.hives.items():
            for component in hive.discover_components_for_capability(capability):
                score = component.success_rate - component.avg_response_time
                results.append(
                    HiveDiscoveryResult(
                        module=hive_name,
                        component_id=component.component_id,
                        capability=capability,
                        score=score,
                        component=component,
                    )
                )
        results.sort(key=lambda r: r.score, reverse=True)
        return results

    def request_collaboration(
        self,
        *,
        requesting_module: str,
        capability: str,
        context: Dict[str, Any],
        broadcast: Optional[bool] = None,
        fanout: Optional[int] = None,
    ) -> List[Any]:
        results = self.discover(capability)
        if not results:
            return []

        use_broadcast = (
            broadcast
            if broadcast is not None
            else self.swarm_policy.broadcast_on_miss
        )
        max_fanout = fanout or self.swarm_policy.max_collaboration_fanout
        targets = results[: max_fanout or 1]

        responses: List[Any] = []
        if not use_broadcast and targets:
            targets = targets[:1]

        for target in targets:
            hive = self.hives.get(target.module)
            if hive is None:
                continue
            response = hive.handle_capability_request(
                request_id=f"module-hive:{requesting_module}:{capability}",
                requesting_plugin=requesting_module,
                capability=capability,
                context=context,
            )
            if response:
                responses.append(response)

        return responses


def _collect_commands(plugin: Any) -> Dict[str, Any]:
    registry: Dict[str, Any] = {}
    commands = getattr(plugin, "commands", None)
    if callable(commands):
        commands = commands()
    if isinstance(commands, dict):
        registry.update(commands)

    for attr in dir(plugin):
        value = getattr(plugin, attr)
        command_name = getattr(value, "_aas_command", None)
        if command_name:
            registry[command_name] = value
    return registry


async def _maybe_await(value: Any) -> Any:
    if inspect.isawaitable(value):
        return await value
    return value
