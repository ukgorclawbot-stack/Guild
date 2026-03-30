from __future__ import annotations

import asyncio
import unittest

from core.intelligence_dashboard_service import IntelligenceDashboardService


class _FakeClient:
    def __init__(self, health=None):
        self._health = health or {"status": "ok"}

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return None

    async def health_check(self):
        return self._health


class _FakeMesh:
    def __init__(self):
        self.requests = []

    def get_mesh_intelligence_report(self):
        return {"nodes": 3, "healthy": True}

    def get_plugin_recommendations(self, capability, context):
        return [{"plugin_name": "alpha", "capability": capability, "context": context}]

    def request_collaboration(
        self,
        *,
        requesting_plugin,
        capability_needed,
        context,
        target_plugin=None,
        priority=0.5,
    ):
        self.requests.append(
            {
                "requesting_plugin": requesting_plugin,
                "capability_needed": capability_needed,
                "context": context,
                "target_plugin": target_plugin,
                "priority": priority,
            }
        )
        return "col-123"


class _FakeSharedService:
    def get_service_statistics(self):
        return {"total_requests": 7}


class IntelligenceDashboardServiceTests(unittest.TestCase):
    def test_health_uses_client_factory(self) -> None:
        service = IntelligenceDashboardService(
            hub=object(),
            intelligence_client_factory=lambda component: _FakeClient(
                {"status": "healthy", "component": component}
            ),
            shared_intelligence_service_factory=lambda hub: _FakeSharedService(),
        )

        result = asyncio.run(service.get_intelligence_health("web_client"))

        self.assertTrue(result["success"])
        self.assertEqual(result["health"]["component"], "web_client")

    def test_service_stats_use_shared_service_factory(self) -> None:
        service = IntelligenceDashboardService(
            hub=object(),
            intelligence_client_factory=lambda component: _FakeClient(),
            shared_intelligence_service_factory=lambda hub: _FakeSharedService(),
        )

        result = service.get_intelligence_service_stats()

        self.assertTrue(result["success"])
        self.assertEqual(result["statistics"]["total_requests"], 7)

    def test_plugin_analytics_returns_mesh_report(self) -> None:
        hub = type("Hub", (), {"plugin_mesh": _FakeMesh()})()
        service = IntelligenceDashboardService(
            hub=hub,
            intelligence_client_factory=lambda component: _FakeClient(),
            shared_intelligence_service_factory=lambda hub: _FakeSharedService(),
        )

        result = service.get_plugin_analytics()

        self.assertEqual(result, {"ok": True, "mesh_report": {"nodes": 3, "healthy": True}})

    def test_collaboration_opportunities_use_default_web_context(self) -> None:
        mesh = _FakeMesh()
        hub = type("Hub", (), {"plugin_mesh": mesh})()
        service = IntelligenceDashboardService(
            hub=hub,
            intelligence_client_factory=lambda component: _FakeClient(),
            shared_intelligence_service_factory=lambda hub: _FakeSharedService(),
        )

        result = service.get_collaboration_opportunities("summarize")

        self.assertTrue(result["ok"])
        self.assertEqual(result["recommendations"][0]["context"], {"source": "web_api"})

    def test_request_plugin_collaboration_defaults_empty_context(self) -> None:
        mesh = _FakeMesh()
        hub = type("Hub", (), {"plugin_mesh": mesh})()
        service = IntelligenceDashboardService(
            hub=hub,
            intelligence_client_factory=lambda component: _FakeClient(),
            shared_intelligence_service_factory=lambda hub: _FakeSharedService(),
        )

        result = service.request_plugin_collaboration(
            requesting_plugin="alpha",
            capability_needed="summarize",
        )

        self.assertEqual(result, {"ok": True, "collaboration_id": "col-123"})
        self.assertEqual(mesh.requests[0]["context"], {})


if __name__ == "__main__":
    unittest.main()
