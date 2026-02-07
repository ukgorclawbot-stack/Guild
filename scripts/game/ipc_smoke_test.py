#!/usr/bin/env python3
"""Smoke test for game_automation IPC handlers without a live bridge."""

from __future__ import annotations

import asyncio
import sys
from typing import Any, Dict

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.config import load_config
from plugins.game_automation.plugin import create_plugin


class DummyBridge:
    def __init__(self) -> None:
        self.handlers: Dict[str, Any] = {}

    def register_handler(self, cmd: str, handler: Any) -> None:
        self.handlers[cmd] = handler

    async def execute_command(self, message: Dict[str, Any]) -> Dict[str, Any]:
        return {"success": True, "data": {"echo": message}}


class DummyHub:
    def __init__(self) -> None:
        self.config = load_config(use_db=False)
        self.ipc_bridge = DummyBridge()


async def main() -> None:
    hub = DummyHub()
    plugin = create_plugin(hub)
    await plugin.initialize()

    print(f"IPC handlers registered: {len(hub.ipc_bridge.handlers)}")

    handler = hub.ipc_bridge.handlers.get("game.function.list")
    if handler:
        print("Function list:", await handler())

    move_handler = hub.ipc_bridge.handlers.get("game.move_to")
    if move_handler:
        print("Move to:", await move_handler(1.0, 2.0, 3.0))

    routes = await plugin.handle_list_routes()
    print("List routes:", routes)

    follow_handler = hub.ipc_bridge.handlers.get("game.follow_route")
    if follow_handler and routes.get("routes"):
        route_name = routes["routes"][0]
        print("Follow route:", await follow_handler(route_name, True))


if __name__ == "__main__":
    asyncio.run(main())
