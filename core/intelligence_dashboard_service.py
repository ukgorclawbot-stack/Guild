"""Internal service layer for intelligence and plugin dashboard routes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Optional


class IntelligenceDashboardService:
    def __init__(
        self,
        *,
        hub: Any,
        intelligence_client_factory: Optional[Callable[[str], Any]] = None,
        shared_intelligence_service_factory: Optional[Callable[[Any], Any]] = None,
    ) -> None:
        self.hub = hub
        self.intelligence_client_factory = (
            intelligence_client_factory or _default_intelligence_client_factory
        )
        self.shared_intelligence_service_factory = (
            shared_intelligence_service_factory
            or _default_shared_intelligence_service_factory
        )

    async def get_intelligence_health(self, component: str = "web_client") -> dict[str, Any]:
        async with self.intelligence_client_factory(component) as client:
            health = await client.health_check()
        return {
            "success": True,
            "health": health,
            "timestamp": datetime.now().isoformat(),
        }

    def get_intelligence_service_stats(self) -> dict[str, Any]:
        service = self.shared_intelligence_service_factory(self.hub)
        stats = service.get_service_statistics()
        return {
            "success": True,
            "statistics": stats,
            "timestamp": datetime.now().isoformat(),
        }

    def get_plugin_analytics(self) -> dict[str, Any]:
        mesh = getattr(self.hub, "plugin_mesh", None)
        if mesh is None:
            return {"ok": False, "message": "Plugin mesh not available"}
        return {"ok": True, "mesh_report": mesh.get_mesh_intelligence_report()}

    def get_collaboration_opportunities(
        self,
        capability: str,
        *,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        mesh = getattr(self.hub, "plugin_mesh", None)
        if mesh is None:
            return {"ok": False, "message": "Plugin mesh not available"}
        recommendations = mesh.get_plugin_recommendations(
            capability=capability,
            context=context or {"source": "web_api"},
        )
        return {"ok": True, "recommendations": recommendations}

    def request_plugin_collaboration(
        self,
        *,
        requesting_plugin: str,
        capability_needed: str,
        context: Optional[dict[str, Any]] = None,
        target_plugin: Optional[str] = None,
        priority: float = 0.5,
    ) -> dict[str, Any]:
        mesh = getattr(self.hub, "plugin_mesh", None)
        if mesh is None:
            return {"ok": False, "message": "Plugin mesh not available"}
        collaboration_id = mesh.request_collaboration(
            requesting_plugin=requesting_plugin,
            capability_needed=capability_needed,
            context=context or {},
            target_plugin=target_plugin,
            priority=priority,
        )
        if collaboration_id:
            return {"ok": True, "collaboration_id": collaboration_id}
        return {"ok": False, "message": "Collaboration request failed"}


def build_intelligence_dashboard_service(hub: Any) -> IntelligenceDashboardService:
    return IntelligenceDashboardService(hub=hub)


def _default_intelligence_client_factory(component: str) -> Any:
    from core.intelligence_client import IntelligenceClient

    return IntelligenceClient(component)


def _default_shared_intelligence_service_factory(hub: Any) -> Any:
    from core.shared_intelligence_service import get_shared_intelligence_service

    return get_shared_intelligence_service(hub)
