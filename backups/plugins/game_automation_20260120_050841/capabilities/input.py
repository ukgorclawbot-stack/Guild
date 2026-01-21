"""Input capability wrappers."""

from typing import Any, Dict


class InputCapabilities:
    def __init__(self, plugin: Any):
        self._plugin = plugin

    async def send_key(self, key: str, duration: float = 0.1) -> Dict[str, Any]:
        return await self._plugin.handle_send_key(key, duration)
