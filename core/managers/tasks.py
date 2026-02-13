from __future__ import annotations

import asyncio
import os
from typing import TYPE_CHECKING, Any

from loguru import logger


if TYPE_CHECKING:  # pragma: no cover
    from core.managers.hub import ManagerHub


def build_task_manager(hub: "ManagerHub") -> Any:
    """Initialize the TaskManager and optional guild kernel wiring.

    Kept as a helper to make `ManagerHub` easier to refactor into smaller modules
    without changing the public import surface.
    """

    from core.task_manager import TaskManager

    task_manager = TaskManager(
        config=hub.config,
        db=hub.db,
        workspace=hub.workspace,
        batch=getattr(hub, "_batch_manager", None),
        ws=hub.ws,
    )

    if getattr(hub, "_batch_manager", None) is not None:
        try:
            task_manager.batch_manager = hub._batch_manager
        except Exception:
            pass

    if getattr(hub, "_guild_kernel", None) is None:
        try:
            from core.guild_kernel import (
                GuildKernel,
                MarkdownGuildAdapter,
                LinearGuildAdapter,
            )

            manifest = None
            try:
                manifest = hub.module_registry.manifests.get("guild")
            except Exception:
                manifest = None

            hub._guild_kernel = GuildKernel(hub=hub, manifest=manifest)
            adapter = MarkdownGuildAdapter(
                task_manager=task_manager,
                guild_manager=task_manager.guild,
            )
            hub._guild_kernel.register_adapter(adapter, primary=True)
            linear_adapter = LinearGuildAdapter(config=hub.config)
            hub._guild_kernel.register_adapter(linear_adapter)
            hive = hub.module_hives.register_kernel("guild", hub._guild_kernel)
            hive.register_component(
                "markdown_board",
                adapter,
                capabilities=adapter.get_capabilities(),
                kind="plugin",
                metadata={"adapter": True},
            )
            hive.register_component(
                "linear_board",
                linear_adapter,
                capabilities=linear_adapter.get_capabilities(),
                kind="plugin",
                metadata={"adapter": True},
            )

            module_hives_enabled = os.getenv(
                "AAS_MODULE_HIVES_ENABLED", "true"
            ).lower() in {"1", "true", "yes", "on"}
            if (
                getattr(hub, "_guild_hive_runtime", None) is None
                and not module_hives_enabled
                and os.getenv("AAS_GUILD_HIVE_RUNTIME", "true").lower()
                in {"1", "true", "yes", "on"}
            ):
                from core.module_hive_runtime import ModuleHiveRuntime

                hub._guild_hive_runtime = ModuleHiveRuntime(
                    hub=hub,
                    module_id="guild",
                    kernel=hub._guild_kernel,
                    swarm_enabled=True,
                    verify_interval_sec=20,
                    repair_backoff_sec=5,
                    max_recursive_repairs=3,
                    heartbeat_interval_sec=30,
                )
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(hub._guild_hive_runtime.start())
                except RuntimeError:
                    logger.debug("Guild hive runtime not started (no event loop).")
        except Exception as exc:
            logger.warning(f"Failed to initialize guild hive kernel: {exc}")

    return task_manager
