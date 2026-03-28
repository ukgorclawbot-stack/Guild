"""IPC handler wiring for game automation."""

from typing import Any, Callable, Dict
from loguru import logger


def register_game_ipc(ipc_bridge: Any, handlers: Dict[str, Callable[..., Any]]) -> None:
    if not ipc_bridge:
        return
    for cmd, handler in handlers.items():
        ipc_bridge.register_handler(cmd, handler)
        logger.debug(f"Registered IPC handler: {cmd}")
