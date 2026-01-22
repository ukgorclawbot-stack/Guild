"""Trainer capability wrappers."""

from typing import Any, Dict, Optional


class TrainerCapabilities:
    def __init__(self, plugin: Any):
        self._plugin = plugin

    async def start(
        self, name: str, difficulty: str = "easy", **kwargs
    ) -> Dict[str, Any]:
        return await self._plugin.handle_trainer_start(name, difficulty, **kwargs)

    async def stop(self, name: str) -> Dict[str, Any]:
        return await self._plugin.handle_trainer_stop(name)

    async def status(self, name: Optional[str] = None) -> Dict[str, Any]:
        return await self._plugin.handle_trainer_status(name)
