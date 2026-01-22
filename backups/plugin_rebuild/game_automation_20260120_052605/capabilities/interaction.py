"""Interaction capability wrappers."""

from typing import Any, Dict, Optional


class InteractionCapabilities:
    def __init__(self, plugin: Any):
        self._plugin = plugin

    async def move_to(
        self, x: float, y: float, z: Optional[float] = None
    ) -> Dict[str, Any]:
        return await self._plugin.handle_move_to(x, y, z)

    async def follow_route(
        self, route_name: str, forward: bool = True
    ) -> Dict[str, Any]:
        return await self._plugin.handle_follow_route(route_name, forward)
