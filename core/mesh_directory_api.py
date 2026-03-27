"""HTTP API for Mesh Directory queries.

Provides REST endpoints for federation-wide capability discovery:
- GET /mesh/providers?capability_id=... - Get providers for capability
- GET /mesh/capabilities?provider_key=... - Get capabilities from provider
- GET /mesh/stats - Get directory statistics
- POST /mesh/advertise - Ingest advertisement
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from loguru import logger

try:
    from fastapi import FastAPI, HTTPException, Query
    from pydantic import BaseModel, Field

    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False


# Pydantic models for request/response validation


class ProviderRefModel(BaseModel):
    """Provider reference for API responses."""

    hive_id: str = Field(..., alias="hiveId")
    instance_id: str = Field(..., alias="instanceId")
    component_id: str = Field(..., alias="componentId")
    node_id: Optional[str] = Field(None, alias="nodeId")
    endpoint: Optional[str] = None

    class Config:
        populate_by_name = True


class ContractRefModel(BaseModel):
    """Contract reference for API responses."""

    id: str
    name: str
    version: str
    direction: str


class ProviderEntryModel(BaseModel):
    """Provider entry for API responses."""

    capability_id: str = Field(..., alias="capabilityId")
    provider: ProviderRefModel
    transports: List[str]
    emitted_utc: str = Field(..., alias="emittedUtc")
    ttl_sec: int = Field(..., alias="ttlSec")
    expires_at: str = Field(..., alias="expiresAt")
    contracts: List[ContractRefModel] = []
    labels: Dict[str, str] = {}

    class Config:
        populate_by_name = True


class MeshStatsModel(BaseModel):
    """Mesh directory statistics for API response."""

    total_entries: int = Field(..., alias="totalEntries")
    unique_providers: int = Field(..., alias="uniqueProviders")
    unique_capabilities: int = Field(..., alias="uniqueCapabilities")
    by_capability: Dict[str, int] = Field(..., alias="byCapability")

    class Config:
        populate_by_name = True


class AdvertisementRequest(BaseModel):
    """Request model for mesh advertisement ingestion."""

    schema_name: str = Field(..., alias="schemaName")
    schema_version: str = Field(..., alias="schemaVersion")
    capability_id: str = Field(..., alias="capabilityId")
    provider: ProviderRefModel
    transports: List[str]
    emitted_utc: str = Field(..., alias="emittedUtc")
    ttl_sec: int = Field(..., alias="ttlSec")
    contracts: List[ContractRefModel] = []
    labels: Dict[str, str] = {}

    class Config:
        populate_by_name = True


class MeshDirectoryAPI:
    """HTTP API wrapper for MeshDirectoryCoordinator.

    Provides REST endpoints for mesh directory queries via FastAPI.
    """

    def __init__(self, coordinator: Any, app: Optional[FastAPI] = None) -> None:
        """Initialize mesh API.

        Args:
            coordinator: MeshDirectoryCoordinator instance
            app: FastAPI app instance (optional; creates one if None)
        """
        if not FASTAPI_AVAILABLE:
            raise RuntimeError(
                "FastAPI is required for MeshDirectoryAPI. "
                "Install: pip install fastapi uvicorn"
            )

        self.coordinator = coordinator
        self.app = app or FastAPI(
            title="Mesh Directory API",
            description="Federation-wide capability discovery",
            version="1.0.0",
        )

        # Register routes
        self._register_routes()
        logger.info("MeshDirectoryAPI initialized")

    def _register_routes(self) -> None:
        """Register all API routes."""

        @self.app.get(
            "/mesh/providers",
            response_model=List[ProviderEntryModel],
            summary="Get providers for capability",
            tags=["Discovery"],
        )
        async def get_providers(capability_id: str = Query(...)):
            """Get list of providers for a capability.

            Args:
                capability_id: Capability identifier (e.g., "screen.capture@1.0.0")

            Returns:
                List of provider entries, sorted by provider_key

            Raises:
                HTTPException: If capability_id is invalid
            """
            if not capability_id or "@" not in capability_id:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid capability_id format; expected 'name@version'",
                )

            try:
                now = datetime.now(timezone.utc)
                entries = self.coordinator.get_providers(capability_id, now=now)

                # Convert to Pydantic models
                results = []
                for entry in entries:
                    provider_ref = ProviderRefModel(
                        hiveId=entry.provider.hive_id,
                        instanceId=entry.provider.instance_id,
                        componentId=entry.provider.component_id,
                        nodeId=entry.provider.node_id,
                        endpoint=entry.provider.endpoint,
                    )

                    contracts = [
                        ContractRefModel(
                            id=c.id,
                            name=c.name,
                            version=c.version,
                            direction=c.direction,
                        )
                        for c in entry.contracts
                    ]

                    result = ProviderEntryModel(
                        capabilityId=entry.capability_id,
                        provider=provider_ref,
                        transports=entry.transports,
                        emittedUtc=entry.emitted_utc.isoformat(),
                        ttlSec=entry.ttl_sec,
                        expiresAt=entry.expires_at.isoformat(),
                        contracts=contracts,
                        labels=entry.labels,
                    )
                    results.append(result)

                return results
            except Exception as e:
                logger.error(f"Failed to get providers for {capability_id}: {e}")
                raise HTTPException(
                    status_code=500,
                    detail=f"Internal error: {str(e)}",
                )

        @self.app.get(
            "/mesh/capabilities",
            response_model=List[str],
            summary="Get capabilities from provider",
            tags=["Discovery"],
        )
        async def get_capabilities(provider_key: str = Query(...)):
            """Get capabilities offered by a provider.

            Args:
                provider_key: Provider key (format: "hive_id/instance_id/component_id")

            Returns:
                Sorted list of capability IDs

            Raises:
                HTTPException: If provider_key is invalid
            """
            if not provider_key or provider_key.count("/") != 2:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid provider_key format; expected 'hive_id/instance_id/component_id'",
                )

            try:
                now = datetime.now(timezone.utc)
                capabilities = self.coordinator.get_capabilities(provider_key, now=now)
                return capabilities
            except Exception as e:
                logger.error(f"Failed to get capabilities for {provider_key}: {e}")
                raise HTTPException(
                    status_code=500,
                    detail=f"Internal error: {str(e)}",
                )

        @self.app.get(
            "/mesh/stats",
            response_model=MeshStatsModel,
            summary="Get mesh directory statistics",
            tags=["Monitoring"],
        )
        async def get_stats():
            """Get current mesh directory statistics.

            Returns:
                Dictionary with total_entries, unique_providers, unique_capabilities,
                and by_capability breakdown
            """
            try:
                now = datetime.now(timezone.utc)
                stats = self.coordinator.get_stats(now=now)
                return MeshStatsModel(
                    totalEntries=stats["total_entries"],
                    uniqueProviders=stats["unique_providers"],
                    uniqueCapabilities=stats["unique_capabilities"],
                    byCapability=stats["by_capability"],
                )
            except Exception as e:
                logger.error(f"Failed to get stats: {e}")
                raise HTTPException(
                    status_code=500,
                    detail=f"Internal error: {str(e)}",
                )

        @self.app.post(
            "/mesh/advertise",
            status_code=201,
            summary="Ingest capability advertisement",
            tags=["Discovery"],
        )
        async def advertise(request: AdvertisementRequest):
            """Ingest a MeshCapabilityAdvertisement.

            Args:
                request: Advertisement request with capability and provider details

            Returns:
                Success status

            Raises:
                HTTPException: If advertisement validation fails
            """
            if request.schema_name != "MeshCapabilityAdvertisement":
                raise HTTPException(
                    status_code=400,
                    detail="Invalid schemaName; expected 'MeshCapabilityAdvertisement'",
                )

            if request.schema_version != "1.0.0":
                raise HTTPException(
                    status_code=400,
                    detail="Invalid schemaVersion; expected '1.0.0'",
                )

            try:
                # Convert Pydantic models back to dict format
                advertisement = {
                    "schemaName": request.schema_name,
                    "schemaVersion": request.schema_version,
                    "capabilityId": request.capability_id,
                    "provider": {
                        "hiveId": request.provider.hive_id,
                        "instanceId": request.provider.instance_id,
                        "componentId": request.provider.component_id,
                        "nodeId": request.provider.node_id,
                        "endpoint": request.provider.endpoint,
                    },
                    "transports": request.transports,
                    "emittedUtc": request.emitted_utc,
                    "ttlSec": request.ttl_sec,
                    "contracts": [
                        {
                            "id": c.id,
                            "name": c.name,
                            "version": c.version,
                            "direction": c.direction,
                        }
                        for c in request.contracts
                    ],
                    "labels": request.labels,
                }

                self.coordinator.ingest_advertisement(advertisement)
                logger.info(
                    f"Advertised capability {request.capability_id} from "
                    f"{request.provider.instance_id}"
                )
                return {"status": "success"}

            except Exception as e:
                logger.error(f"Failed to ingest advertisement: {e}")
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid advertisement: {str(e)}",
                )

        @self.app.get(
            "/mesh/health",
            summary="Health check",
            tags=["Health"],
        )
        async def health():
            """Health check endpoint.

            Returns:
                Status and coordinator statistics
            """
            try:
                now = datetime.now(timezone.utc)
                stats = self.coordinator.get_stats(now=now)
                return {
                    "status": "healthy",
                    "stats": {
                        "total_entries": stats["total_entries"],
                        "unique_providers": stats["unique_providers"],
                        "unique_capabilities": stats["unique_capabilities"],
                    },
                }
            except Exception as e:
                logger.error(f"Health check failed: {e}")
                return {
                    "status": "degraded",
                    "error": str(e),
                }

    def get_app(self) -> FastAPI:
        """Get the FastAPI app instance.

        Returns:
            FastAPI application
        """
        return self.app
