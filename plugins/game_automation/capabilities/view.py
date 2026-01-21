"""View/state capability wrappers."""

from typing import Any, Dict


class ViewCapabilities:
    def __init__(self, plugin: Any):
        self._plugin = plugin

    async def get_position(self) -> Dict[str, Any]:
        return await self._plugin.handle_get_position()
