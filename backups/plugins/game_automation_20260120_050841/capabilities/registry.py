"""Capability registry for game automation."""

from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, List


@dataclass(frozen=True)
class Capability:
    name: str
    description: str
    args: Dict[str, str]
    handler: Callable[..., Awaitable[Dict[str, Any]]]


class CapabilityRegistry:
    def __init__(self):
        self._capabilities: Dict[str, Capability] = {}

    def register(self, capability: Capability) -> None:
        self._capabilities[capability.name] = capability

    def list(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": cap.name,
                "description": cap.description,
                "args": cap.args,
            }
            for cap in self._capabilities.values()
        ]

    def get(self, name: str) -> Capability:
        if name not in self._capabilities:
            available = ", ".join(sorted(self._capabilities.keys()))
            raise ValueError(f"Unknown capability '{name}'. Available: {available}")
        return self._capabilities[name]
