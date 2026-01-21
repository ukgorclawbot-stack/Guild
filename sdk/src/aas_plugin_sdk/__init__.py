from __future__ import annotations

from typing import Any, Callable, Dict, Optional

__all__ = ["PluginBase", "command", "job"]


def command(name: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        setattr(func, "_aas_command", name)
        return func

    return decorator


def job(name: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        setattr(func, "_aas_job", name)
        return func

    return decorator


class PluginBase:
    id: str = ""
    name: str = ""
    version: str = ""
    capabilities: Optional[list[str]] = None
    commands: Dict[str, Callable[..., Any]]
    jobs: Dict[str, Callable[..., Any]]
    ui: Dict[str, Any]
    hub: Any

    def __init__(self) -> None:
        self.commands = {}
        self.jobs = {}
        self.ui = {}
        self.hub = None

    async def on_start(self) -> None:
        return None

    async def on_stop(self) -> None:
        return None
