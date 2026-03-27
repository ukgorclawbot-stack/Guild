"""Tests for Mesh Directory enhancements: API and emitter.

Tests HTTP API endpoints and advertisement emitter functionality.
"""

import pytest
import asyncio
from datetime import datetime, timezone
from unittest.mock import Mock, AsyncMock, MagicMock

from core.mesh_directory_coordinator import MeshDirectoryCoordinator

# Test API only if FastAPI is available
try:
    from core.mesh_directory_api import MeshDirectoryAPI, ProviderRefModel

    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False

# Test emitter
from core.mesh_advertisement_emitter import MeshAdvertisementEmitter


@pytest.mark.skipif(not FASTAPI_AVAILABLE, reason="FastAPI not available")
class TestMeshDirectoryAPI:
    """Tests for MeshDirectoryAPI REST endpoints."""

    @pytest.fixture
    def mesh_directory(self) -> MeshDirectoryCoordinator:
        """Create a fresh mesh directory."""
        return MeshDirectoryCoordinator()

    @pytest.fixture
    def api(self, mesh_directory: MeshDirectoryCoordinator):
        """Create mesh API instance."""
        return MeshDirectoryAPI(mesh_directory)

    @pytest.fixture
    def base_time(self) -> datetime:
        """Base time for testing."""
        return datetime.now(timezone.utc)

    @pytest.fixture
    def sample_advertisement(self, base_time: datetime) -> dict:
        """Sample advertisement for testing."""
        return {
            "capabilityId": "test.capability@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin.test",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }

    def test_api_initialization(self, api: MeshDirectoryAPI):
        """Test API initializes with FastAPI app."""
        assert api.app is not None
        assert api.coordinator is not None

    def test_api_has_endpoints(self, api: MeshDirectoryAPI):
        """Test API has all required endpoints registered."""
        routes = {route.path for route in api.app.routes}
        assert "/mesh/providers" in routes
        assert "/mesh/capabilities" in routes
        assert "/mesh/stats" in routes
        assert "/mesh/advertise" in routes
        assert "/mesh/health" in routes

    @pytest.mark.asyncio
    async def test_get_providers_endpoint(
        self,
        api: MeshDirectoryAPI,
        mesh_directory: MeshDirectoryCoordinator,
        sample_advertisement: dict,
        base_time: datetime,
    ):
        """Test GET /mesh/providers endpoint."""
        mesh_directory.ingest_advertisement(sample_advertisement)

        # Simulate endpoint call
        from fastapi.testclient import TestClient

        client = TestClient(api.app)
        response = client.get("/mesh/providers?capability_id=test.capability@1.0.0")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["capabilityId"] == "test.capability@1.0.0"
        assert data[0]["provider"]["instanceId"] == "dev-01"

    @pytest.mark.asyncio
    async def test_get_providers_invalid_capability_id(self, api: MeshDirectoryAPI):
        """Test GET /mesh/providers with invalid capability_id."""
        from fastapi.testclient import TestClient

        client = TestClient(api.app)
        response = client.get("/mesh/providers?capability_id=invalid")

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_get_capabilities_endpoint(
        self,
        api: MeshDirectoryAPI,
        mesh_directory: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test GET /mesh/capabilities endpoint."""
        # Add multiple capabilities from same provider
        for i in range(3):
            ad = {
                "capabilityId": f"cap{i}@1.0.0",
                "provider": {
                    "hiveId": "local",
                    "instanceId": "dev-01",
                    "componentId": "plugin.test",
                },
                "transports": ["event_bus"],
                "emittedUtc": base_time.isoformat(),
                "ttlSec": 30,
            }
            mesh_directory.ingest_advertisement(ad)

        from fastapi.testclient import TestClient

        client = TestClient(api.app)
        response = client.get(
            "/mesh/capabilities?provider_key=local/dev-01/plugin.test"
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        assert "cap0@1.0.0" in data

    @pytest.mark.asyncio
    async def test_get_capabilities_invalid_provider_key(self, api: MeshDirectoryAPI):
        """Test GET /mesh/capabilities with invalid provider_key."""
        from fastapi.testclient import TestClient

        client = TestClient(api.app)
        response = client.get("/mesh/capabilities?provider_key=invalid")

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_get_stats_endpoint(
        self,
        api: MeshDirectoryAPI,
        mesh_directory: MeshDirectoryCoordinator,
        sample_advertisement: dict,
    ):
        """Test GET /mesh/stats endpoint."""
        mesh_directory.ingest_advertisement(sample_advertisement)

        from fastapi.testclient import TestClient

        client = TestClient(api.app)
        response = client.get("/mesh/stats")

        assert response.status_code == 200
        data = response.json()
        assert data["totalEntries"] == 1
        assert data["uniqueProviders"] == 1
        assert data["uniqueCapabilities"] == 1

    @pytest.mark.asyncio
    async def test_advertise_endpoint(self, api: MeshDirectoryAPI, base_time: datetime):
        """Test POST /mesh/advertise endpoint."""
        from fastapi.testclient import TestClient

        client = TestClient(api.app)

        payload = {
            "schemaName": "MeshCapabilityAdvertisement",
            "schemaVersion": "1.0.0",
            "capabilityId": "new.capability@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-02",
                "componentId": "plugin.new",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }

        response = client.post("/mesh/advertise", json=payload)

        assert response.status_code == 201
        assert response.json()["status"] == "success"

        # Verify it was ingested
        response = client.get("/mesh/stats")
        assert response.json()["totalEntries"] == 1

    @pytest.mark.asyncio
    async def test_advertise_invalid_schema_name(
        self, api: MeshDirectoryAPI, base_time: datetime
    ):
        """Test POST /mesh/advertise with invalid schema name."""
        from fastapi.testclient import TestClient

        client = TestClient(api.app)

        payload = {
            "schemaName": "InvalidSchema",
            "schemaVersion": "1.0.0",
            "capabilityId": "test@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin.test",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }

        response = client.post("/mesh/advertise", json=payload)
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_health_endpoint(
        self,
        api: MeshDirectoryAPI,
        mesh_directory: MeshDirectoryCoordinator,
        sample_advertisement: dict,
    ):
        """Test GET /mesh/health endpoint."""
        mesh_directory.ingest_advertisement(sample_advertisement)

        from fastapi.testclient import TestClient

        client = TestClient(api.app)
        response = client.get("/mesh/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["stats"]["total_entries"] == 1


class TestMeshAdvertisementEmitter:
    """Tests for MeshAdvertisementEmitter."""

    @pytest.fixture
    def hub_mock(self) -> Mock:
        """Create a mock hub."""
        hub = Mock()
        hub.instance_id = "test-instance"
        hub.hive_id = "local"
        return hub

    @pytest.fixture
    def event_bus_mock(self) -> Mock:
        """Create a mock event bus."""
        event_bus = Mock()
        event_bus.publish = AsyncMock()
        return event_bus

    @pytest.fixture
    def emitter(self, hub_mock: Mock, event_bus_mock: Mock) -> MeshAdvertisementEmitter:
        """Create an emitter instance."""
        return MeshAdvertisementEmitter(
            hub=hub_mock,
            event_bus=event_bus_mock,
            ttl_sec=30,
        )

    def test_emitter_initialization(self, emitter: MeshAdvertisementEmitter):
        """Test emitter initializes correctly."""
        assert emitter.ttl_sec == 30
        assert emitter.refresh_interval_sec == 15  # ttl_sec // 2
        assert not emitter._running

    @pytest.mark.asyncio
    async def test_start_and_stop(self, emitter: MeshAdvertisementEmitter):
        """Test emitter start and stop."""
        assert not emitter._running
        await emitter.start()
        assert emitter._running

        await emitter.stop()
        assert not emitter._running

    @pytest.mark.asyncio
    async def test_emit_once(
        self, emitter: MeshAdvertisementEmitter, event_bus_mock: Mock
    ):
        """Test emitting a single advertisement."""
        await emitter.emit_once("test.capability@1.0.0", "plugin.test")

        # Verify event was published
        assert event_bus_mock.publish.called
        call_args = event_bus_mock.publish.call_args
        envelope = call_args[0][0]

        assert envelope["kind"] == "mesh"
        assert envelope["topic"] == "mesh.capability.advertise.v1"
        assert envelope["payload"]["capabilityId"] == "test.capability@1.0.0"

    @pytest.mark.asyncio
    async def test_emit_without_event_bus(self, hub_mock: Mock):
        """Test emitting without event bus (should not error)."""
        emitter = MeshAdvertisementEmitter(hub=hub_mock, event_bus=None)
        # Should not raise
        await emitter.emit_once("test.capability@1.0.0", "plugin.test")

    def test_advertisement_structure(self, emitter: MeshAdvertisementEmitter):
        """Test advertisement has correct structure."""
        now = datetime.now(timezone.utc)
        ad = emitter._build_advertisement(
            capability_id="screen.capture@1.0.0",
            component_id="plugins.screen",
            emitted_utc=now,
        )

        assert ad["schemaName"] == "MeshCapabilityAdvertisement"
        assert ad["schemaVersion"] == "1.0.0"
        assert ad["capabilityId"] == "screen.capture@1.0.0"
        assert ad["provider"]["hiveId"] == "local"
        assert ad["provider"]["instanceId"] == "test-instance"
        assert ad["provider"]["componentId"] == "plugins.screen"
        assert ad["ttlSec"] == 30
        assert "capability" in ad
        assert ad["capability"]["name"] == "screen.capture"
        assert ad["capability"]["version"] == "1.0.0"

    def test_should_refresh(self, emitter: MeshAdvertisementEmitter):
        """Test refresh interval logic."""
        now = datetime.now(timezone.utc)
        cap_id = "test@1.0.0"

        # First call should require refresh (no history)
        assert emitter._should_refresh(cap_id, now)

        # Set last advertised
        from datetime import timedelta

        emitter._last_advertised[cap_id] = now - timedelta(seconds=10)

        # Should not refresh yet (refresh interval is 15s)
        assert not emitter._should_refresh(cap_id, now)

        # Should refresh after interval passes
        future = now + timedelta(seconds=20)
        assert emitter._should_refresh(cap_id, future)

    def test_get_advertised_capabilities(self, emitter: MeshAdvertisementEmitter):
        """Test getting list of advertised capabilities."""
        now = datetime.now(timezone.utc)
        emitter._last_advertised["cap1@1.0.0"] = now
        emitter._last_advertised["cap2@1.0.0"] = now
        emitter._last_advertised["cap0@1.0.0"] = now

        caps = emitter.get_advertised_capabilities()
        assert len(caps) == 3
        assert caps == ["cap0@1.0.0", "cap1@1.0.0", "cap2@1.0.0"]  # Sorted

    def test_get_stats(self, emitter: MeshAdvertisementEmitter):
        """Test getting emitter statistics."""
        now = datetime.now(timezone.utc)
        emitter._last_advertised["cap1@1.0.0"] = now
        emitter._last_advertised["cap2@1.0.0"] = now

        stats = emitter.get_stats()
        assert stats["advertised_count"] == 2
        assert len(stats["advertised_capabilities"]) == 2
        assert not stats["running"]
        assert stats["ttl_sec"] == 30

    @pytest.mark.asyncio
    async def test_refresh_loop_integration(
        self,
        hub_mock: Mock,
        event_bus_mock: Mock,
    ):
        """Test refresh loop runs and discovers capabilities."""
        # Setup hub with capabilities
        hub_mock.plugin_manager = Mock()
        hub_mock.plugin_manager.capabilities = Mock()
        hub_mock.plugin_manager.capabilities._registry = {
            "test.cap@1.0.0": [Mock(plugin="test_plugin", component="plugin.test")]
        }

        emitter = MeshAdvertisementEmitter(
            hub=hub_mock,
            event_bus=event_bus_mock,
            ttl_sec=10,
            refresh_interval_sec=1,  # Short interval for testing
        )

        await emitter.start()
        await asyncio.sleep(0.5)  # Let loop run once
        await emitter.stop()

        # Verify advertisement was emitted
        assert event_bus_mock.publish.called
