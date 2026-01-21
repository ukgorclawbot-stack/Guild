"""Adapter interfaces for game automation."""

from typing import Protocol, Dict, Any, Optional


class GameAdapter(Protocol):
    """Protocol for game adapter transport implementations."""

    async def goto(self, x: float, y: float, z: Optional[float] = None) -> Dict[str, Any]:
        ...

    async def send_key(self, key: str, duration: float = 0.1) -> Dict[str, Any]:
        ...

    async def get_position(self) -> Dict[str, Any]:
        ...

    async def get_game_state(self) -> Dict[str, Any]:
        ...
