from __future__ import annotations

import asyncio
import inspect
from typing import Any, Dict, Optional, cast

from loguru import logger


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


async def _invoke_execute_capability(
    plugin: Any, capability: str, args: Dict[str, Any]
) -> Any:
    """Best-effort bridge for plugins that implement execute_capability().

    Many unified/universalized plugins expose capabilities through
    execute_capability(data, context, ...). This helper keeps the router
    compatible with both command-map plugins and capability-first plugins.
    """

    handler = getattr(plugin, "execute_capability", None)
    if not callable(handler):
        raise RuntimeError("execute_capability not available")
    context = {"capability": capability, "source": "capability_router"}
    try:
        result = handler(args or {}, context)
    except TypeError:
        # Some implementations require keyword arguments.
        result = handler(data=args or {}, context=context)
    return await _maybe_await(result)


async def _maybe_await(result: Any) -> Any:
    if inspect.isawaitable(result):
        return await result
    return result


async def _cancel_tasks(tasks: list[asyncio.Task]) -> None:
    for task in tasks:
        if not task.done():
            task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def _invoke_with_timeout(
    hive: Any,
    capability: str,
    args: Dict[str, Any],
    timeout: Optional[float],
) -> Any:
    if timeout and timeout > 0:
        return await asyncio.wait_for(
            hive.invoke_capability(capability, args), timeout=timeout
        )
    return await hive.invoke_capability(capability, args)


async def _invoke_with_limits(
    hive: Any,
    capability: str,
    args: Dict[str, Any],
    *,
    timeout: Optional[float],
    semaphore: Optional[asyncio.Semaphore],
) -> Any:
    if semaphore is None:
        return await _invoke_with_timeout(hive, capability, args, timeout)
    async with semaphore:
        return await _invoke_with_timeout(hive, capability, args, timeout)


class CapabilityRouter:
    def __init__(
        self,
        hub: Any,
        swarm_coordinator: Optional[Any] = None,
        mesh_directory: Optional[Any] = None,
    ) -> None:
        self.hub = hub
        self.swarm_coordinator = swarm_coordinator
        self.mesh_directory = mesh_directory
        self._capability_semaphores: Dict[str, tuple[int, asyncio.Semaphore]] = {}

    def _get_capability_semaphore(
        self, capability: str, limit: Optional[int]
    ) -> Optional[asyncio.Semaphore]:
        if not limit or limit <= 0:
            return None
        entry = self._capability_semaphores.get(capability)
        if entry is None or entry[0] != limit:
            sem = asyncio.Semaphore(limit)
            self._capability_semaphores[capability] = (limit, sem)
            return sem
        return entry[1]

    def _get_swarm_provider(self, capability: str) -> Optional[str]:
        """
        Get provider for capability from swarm coordinator if available.
        Returns provider instance_id if found, None otherwise.
        """
        if self.swarm_coordinator is None:
            return None
        try:
            assignment = self.swarm_coordinator.assign_provider(capability)
            if assignment and assignment.primary:
                return assignment.primary.instance_id
        except Exception as e:
            logger.debug(f"Swarm assignment lookup failed for {capability}: {e}")
        return None

    def _get_mesh_provider(self, capability: str) -> Optional[str]:
        """
        Get provider for capability from mesh directory (best-effort hint).
        Returns provider instance_id of first valid provider, None if none available.
        Mesh is used only as a hint layer after local and swarm are checked.
        """
        if self.mesh_directory is None:
            return None
        try:
            # Use current time for mesh queries to filter expired entries
            from datetime import datetime, timezone

            now = datetime.now(timezone.utc)
            entries = self.mesh_directory.get_providers(capability, now=now)
            if entries and len(entries) > 0:
                # Return first provider's instance_id (list is sorted by provider_key)
                return entries[0].provider.instance_id
        except Exception as e:
            logger.debug(f"Mesh directory lookup failed for {capability}: {e}")
        return None

    async def invoke(
        self,
        capability: str,
        args: Optional[Dict[str, Any]] = None,
        provider: Optional[str] = None,
    ) -> Any:
        args = args or {}
        module_registry = getattr(self.hub, "module_registry", None)
        if module_registry is not None:
            hive = module_registry.find_capability(capability, provider=provider)
            if hive is not None:
                return await _maybe_await(
                    hive.kernel.handle_capability(capability, args)
                )
            if provider and provider in module_registry.hives:
                raise RuntimeError(
                    f"Capability missing in module {provider}: {capability}"
                )
        module_hives = getattr(self.hub, "module_hives", None)
        if module_hives is not None:
            if provider and provider in module_hives.hives:
                hive = module_hives.hives[provider]
                if hive.resolve_component(capability) is None:
                    raise RuntimeError(
                        f"Capability missing in module {provider}: {capability}"
                    )
                return await hive.invoke_capability(capability, args)
            if provider is None:
                matches = module_hives.discover(capability)
                if matches:
                    fanout = None
                    timeout = None
                    concurrency_limit = None
                    if getattr(module_hives, "swarm_policy", None) is not None:
                        fanout = module_hives.swarm_policy.max_collaboration_fanout
                        timeout = module_hives.swarm_policy.invoke_timeout_sec
                        concurrency_limit = (
                            module_hives.swarm_policy.max_parallel_invocations
                        )
                    if fanout:
                        matches = matches[:fanout]

                    semaphore = self._get_capability_semaphore(
                        capability, concurrency_limit
                    )

                    tasks: list[asyncio.Task] = []
                    for match in matches:
                        hive = module_hives.hives.get(match.module)
                        if hive is None:
                            continue
                        hive_policy = getattr(hive, "swarm_policy", None)
                        hive_timeout = timeout
                        if hive_policy and hive_policy.invoke_timeout_sec is not None:
                            hive_timeout = hive_policy.invoke_timeout_sec
                        tasks.append(
                            asyncio.create_task(
                                _invoke_with_limits(
                                    hive,
                                    capability,
                                    args,
                                    timeout=hive_timeout,
                                    semaphore=semaphore,
                                )
                            )
                        )

                    if tasks:
                        errors = []
                        try:
                            for task in asyncio.as_completed(tasks):
                                try:
                                    result = await task
                                    pending = [t for t in tasks if t is not task]
                                    if pending:
                                        asyncio.create_task(_cancel_tasks(pending))
                                    return result
                                except Exception as exc:
                                    errors.append(str(exc))
                        finally:
                            pending = [t for t in tasks if not t.done()]
                            if pending:
                                await _cancel_tasks(pending)
                        if errors:
                            logger.debug(
                                "Module hive routing failed for %s: %s",
                                capability,
                                "; ".join(errors),
                            )
        providers = self.hub.plugin_manager.capabilities.get_providers(capability)
        if not providers:
            try:
                self.hub.plugin_manager.ensure_discovered()
            except Exception:
                pass
            providers = self.hub.plugin_manager.capabilities.get_providers(capability)
        if not providers:
            await self._warm_runtime_provider(capability)
            providers = self.hub.plugin_manager.capabilities.get_providers(capability)
        if not providers:
            raise RuntimeError(f"Capability missing: {capability}")

        selected = None
        if provider:
            for candidate in providers:
                if candidate.plugin == provider:
                    selected = candidate
                    break
            if not selected:
                raise RuntimeError(
                    f"Capability provider not found: {provider} ({capability})"
                )
        else:
            # Provider selection order (per CAPABILITY_ID_AND_ROUTING.md):
            # 1) Local provider (if available in providers list)
            # 2) Swarm primary (if assigned and available)
            # 3) Mesh best candidate (best-effort hint)
            # 4) First provider (fallback)

            # Check swarm assignment first if available
            swarm_provider = self._get_swarm_provider(capability)
            if swarm_provider:
                for candidate in providers:
                    if (
                        hasattr(candidate, "instance_id")
                        and candidate.instance_id == swarm_provider
                    ):
                        selected = candidate
                        logger.debug(
                            f"Selected provider from swarm assignment: {swarm_provider}"
                        )
                        break

            # Check mesh for hint if swarm didn't find a match
            if not selected:
                mesh_provider = self._get_mesh_provider(capability)
                if mesh_provider:
                    for candidate in providers:
                        if (
                            hasattr(candidate, "instance_id")
                            and candidate.instance_id == mesh_provider
                        ):
                            selected = candidate
                            logger.debug(
                                f"Selected provider from mesh hint: {mesh_provider}"
                            )
                            break

            # Fallback to first provider if swarm and mesh don't provide matches
            if not selected:
                selected = providers[0]

        plugin_id = selected.plugin

        policy = "runtime_prefer"
        config = getattr(self.hub, "config", None)
        if config is not None:
            policy = getattr(config, "plugin_execution_policy", policy) or policy
        policy = str(policy).strip().lower()

        runtime = getattr(self.hub, "plugin_runtime", None)
        runtime_can_start = runtime is not None and callable(
            getattr(runtime, "can_start", None)
        )

        if policy != "inproc_only":
            if not runtime_can_start:
                if policy == "runtime_only":
                    raise RuntimeError(
                        f"Plugin runtime required by policy but unavailable ({plugin_id})"
                    )
            else:
                runtime_any: Any = cast(Any, runtime)
                try:
                    if runtime_any.can_start(plugin_id):
                        return await runtime_any.invoke_command(
                            plugin_id, capability, args
                        )
                    if policy == "runtime_only":
                        raise RuntimeError(
                            f"Plugin runtime required by policy but cannot start ({plugin_id})"
                        )
                except Exception as exc:
                    if policy == "runtime_only":
                        raise RuntimeError(
                            f"Runtime-only policy blocked fallback for {plugin_id}: {exc}"
                        ) from exc
                    logger.debug(
                        "Runtime invoke failed for %s (%s): %s",
                        plugin_id,
                        capability,
                        exc,
                    )

        if policy == "runtime_only":
            raise RuntimeError(
                f"Runtime-only policy prevented in-process plugin execution ({plugin_id})"
            )

        plugin_instance = self.hub.plugin_manager.get_plugin(plugin_id)
        if plugin_instance is None:
            plugin_instance = await self.hub.plugin_manager.start_plugin(plugin_id)
        if plugin_instance is None:
            raise RuntimeError(f"Plugin not available: {plugin_id}")

        commands = _collect_commands(plugin_instance)
        handler = commands.get(capability)

        if handler is not None:
            try:
                return await _maybe_await(handler(**args))
            except TypeError:
                return await _maybe_await(handler(args))

        # Fallback: capability-first plugins (UnifiedPluginBase, universalized)
        if hasattr(plugin_instance, "execute_capability"):
            try:
                return await _invoke_execute_capability(
                    plugin_instance, capability, args
                )
            except Exception as exc:
                raise RuntimeError(
                    f"Capability handler missing for {capability} in {plugin_id}: {exc}"
                ) from exc

        raise RuntimeError(
            f"Capability handler missing for {capability} in {plugin_id}"
        )

    async def invoke_best_effort(
        self,
        capability: str,
        args: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        try:
            result = await self.invoke(capability, args=args)
            return {"ok": True, "result": result}
        except Exception as exc:
            logger.warning(f"Capability invoke failed for {capability}: {exc}")
            return {"ok": False, "error": str(exc)}

    def get_tool_descriptors(self) -> List[Dict[str, Any]]:
        """Retrieve tool descriptors from the tool catalog."""
        if hasattr(self.hub, "tool_catalog"):
            return self.hub.tool_catalog.list_tools()
        return []

    def register_tool(self, tool_def: Dict[str, Any]) -> None:
        """Register a new tool in the catalog."""
        if hasattr(self.hub, "tool_catalog"):
            tool_id = tool_def.get("tool_id")
            name = tool_def.get("name")
            owner = tool_def.get("owner", "unknown")
            if not tool_id or not name:
                raise ValueError("Tool definition must contain tool_id and name")
            self.hub.tool_catalog.add_tool(tool_id, name, owner)
        else:
            logger.warning("Cannot register tool: tool_catalog not available on hub")

    def update_tool_status(self, tool_id: str, enabled: bool) -> None:
        """Update tool status in the catalog."""
        if hasattr(self.hub, "tool_catalog"):
            status = "approved" if enabled else "disabled"
            self.hub.tool_catalog.update_status(tool_id, status)
        else:
            logger.warning(
                "Cannot update tool status: tool_catalog not available on hub"
            )

    async def _warm_runtime_provider(self, capability: str) -> None:
        runtime = getattr(self.hub, "plugin_runtime", None)
        if runtime is None:
            return

        # Prefer starting known plugins from the manifest registry first.
        try:
            self.hub.plugin_manager.ensure_discovered()
            plugin_ids = list(getattr(self.hub.plugin_manager, "_registry", {}).keys())
        except Exception:
            plugin_ids = []
        if not plugin_ids:
            plugin_ids = list(runtime.list_installed().keys())

        running = runtime.list_running()
        candidates = [pid for pid in plugin_ids if pid not in running]
        for plugin_id in candidates:
            try:
                if getattr(runtime, "can_start", None) and not runtime.can_start(
                    plugin_id
                ):
                    continue
                await runtime.start_plugin(plugin_id)
                for _ in range(6):
                    await asyncio.sleep(0.2)
                    providers = self.hub.plugin_manager.capabilities.get_providers(
                        capability
                    )
                    if providers:
                        return
            except Exception as exc:
                logger.debug(f"Runtime warm-up failed for {plugin_id}: {exc}")
