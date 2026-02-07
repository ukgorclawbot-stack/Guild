"""
Resource Broker - Negotiates resource allocations via distributed mesh.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class BrokerState:
    initialized: bool = False


class ResourceBrokerPlugin:
    id = "resource_broker"
    version = "0.1.0"
    capabilities = [
        "resource.negotiate",
        "resource.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.state = BrokerState()

    def commands(self) -> Dict[str, Any]:
        return {
            "resource.negotiate": self.negotiate,
            "resource.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {"ok": True, "plugin": self.id, "initialized": self.state.initialized}

    async def negotiate(
        self,
        requesting_node: str,
        resource_requirements: Dict[str, Any],
        deadline_iso: Optional[str] = None,
    ) -> Dict[str, Any]:
        mesh = self._get_distributed_mesh()
        if mesh is None:
            return {"ok": False, "error": "distributed mesh not available"}
        if not requesting_node:
            return {"ok": False, "error": "requesting_node is required"}
        if not resource_requirements:
            return {"ok": False, "error": "resource_requirements is required"}

        # Deadline parsing is optional; mesh will create default deadline if None.
        deadline = None
        if deadline_iso:
            try:
                from datetime import datetime

                deadline = datetime.fromisoformat(deadline_iso)
            except Exception:
                return {"ok": False, "error": "invalid deadline_iso"}

        result = await mesh.negotiate_resources(
            requesting_node=requesting_node,
            resource_requirements=resource_requirements,
            deadline=deadline,
        )
        self.state.initialized = True
        return {"ok": True, "allocation": result}

    def _get_distributed_mesh(self):
        if not self.hub or not hasattr(self.hub, "hive_integration"):
            return None
        integration = getattr(self.hub, "hive_integration", None)
        if integration is None:
            return None
        return getattr(integration, "distributed_mesh", None)


def register(hub: Optional[Any] = None) -> ResourceBrokerPlugin:
    return ResourceBrokerPlugin(hub)

