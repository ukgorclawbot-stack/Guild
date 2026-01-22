"""Home Assistant Integration Plugin - REST API wrapper for smart home automation."""

from loguru import logger
from typing import Optional, Dict, Any, List, Callable
import aiohttp
import asyncio
from pydantic import Field
from pydantic_settings import BaseSettings


class HAConfig(BaseSettings):
    """Home Assistant configuration."""

    enabled: bool = Field(default=False, alias="HA_ENABLED")
    ha_url: str = Field(default="http://localhost:8123", alias="HA_URL")
    ha_token: str = Field(default="", alias="HA_TOKEN")
    sync_interval: int = Field(default=30, alias="HA_SYNC_INTERVAL")
    entity_filter: str = Field(default="", alias="HA_ENTITY_FILTER")

    class Config:
        env_file = ".env"


class HomeAssistantService:
    """Home Assistant API client with complete REST integration."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize HA service with config dict or .env fallback."""
        if isinstance(config, dict):
            self.config = HAConfig(**config)
        else:
            self.config = HAConfig()

        self.session: Optional[aiohttp.ClientSession] = None
        self._entity_cache: Dict[str, Any] = {}
        self._event_listeners: Dict[str, List[Callable]] = {}
        self._sync_task: Optional[asyncio.Task] = None
        logger.info(f"HomeAssistantService initialized: {self.config.ha_url}")

    async def connect(self):
        """Create aiohttp session with Bearer auth."""
        if not self.session:
            headers = {}
            if self.config.ha_token:
                headers["Authorization"] = f"Bearer {self.config.ha_token}"
            self.session = aiohttp.ClientSession(headers=headers)

            # Verify connection
            try:
                async with self.session.get(f"{self.config.ha_url}/api/") as resp:
                    if resp.status == 200:
                        logger.info(
                            f"✓ Connected to Home Assistant at {self.config.ha_url}"
                        )
                    else:
                        logger.warning(f"HA API returned status {resp.status}")
            except Exception as e:
                logger.error(f"Failed to verify HA connection: {e}")

    async def disconnect(self):
        """Close session and stop sync task."""
        if self._sync_task:
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass

        if self.session:
            await self.session.close()
            self.session = None
        logger.info("Disconnected from Home Assistant")

    async def discover_entities(
        self, domain_filter: Optional[str] = None
    ) -> Dict[str, Any]:
        """Discover entities, optionally filtered by domain (e.g., 'light', 'switch')."""
        await self.connect()
        try:
            async with self.session.get(f"{self.config.ha_url}/api/states") as resp:
                if resp.status == 200:
                    all_entities = await resp.json()

                    # Filter if domain specified
                    if domain_filter:
                        entities = [
                            e
                            for e in all_entities
                            if e.get("entity_id", "").startswith(domain_filter)
                        ]
                    else:
                        entities = all_entities

                    # Cache entities
                    self._entity_cache = {e.get("entity_id"): e for e in entities}

                    logger.info(
                        f"Discovered {len(entities)} entities"
                        + (f" (domain: {domain_filter})" if domain_filter else "")
                    )

                    return {
                        "status": "success",
                        "count": len(entities),
                        "entities": [
                            {
                                "entity_id": e.get("entity_id"),
                                "state": e.get("state"),
                                "attributes": e.get("attributes", {}),
                            }
                            for e in entities
                        ],
                    }
                else:
                    logger.error(f"HA API error: {resp.status}")
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"Discovery failed: {e}")
            return {"status": "error", "message": str(e)}

    async def call_service(
        self, domain: str, service: str, entity_id: Optional[str] = None, **service_data
    ) -> Dict[str, Any]:
        """Call a Home Assistant service (e.g., 'light.turn_on')."""
        await self.connect()
        try:
            url = f"{self.config.ha_url}/api/services/{domain}/{service}"

            # Add entity_id if provided
            data = service_data.copy()
            if entity_id:
                data["entity_id"] = entity_id

            async with self.session.post(url, json=data) as resp:
                if resp.status == 200:
                    await resp.json()
                    logger.info(f"✓ Service call {domain}.{service} completed")
                    return {"status": "success"}
                else:
                    error_text = await resp.text()
                    logger.error(f"Service call failed: {resp.status} - {error_text}")
                    return {
                        "status": "error",
                        "code": resp.status,
                        "message": error_text,
                    }
        except Exception as e:
            logger.error(f"Service call failed: {e}")
            return {"status": "error", "message": str(e)}

    async def get_state(self, entity_id: str) -> Dict[str, Any]:
        """Get current state of a specific entity."""
        await self.connect()
        try:
            async with self.session.get(
                f"{self.config.ha_url}/api/states/{entity_id}"
            ) as resp:
                if resp.status == 200:
                    state = await resp.json()
                    self._entity_cache[entity_id] = state
                    return {
                        "status": "success",
                        "entity_id": entity_id,
                        "state": state.get("state"),
                        "attributes": state.get("attributes", {}),
                        "last_changed": state.get("last_changed"),
                    }
                else:
                    logger.error(f"Entity not found: {entity_id}")
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"State retrieval failed: {e}")
            return {"status": "error", "message": str(e)}

    async def set_state(
        self, entity_id: str, state: str, attributes: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Set entity state directly (advanced)."""
        await self.connect()
        try:
            data = {"state": state}
            if attributes:
                data["attributes"] = attributes

            url = f"{self.config.ha_url}/api/states/{entity_id}"
            async with self.session.post(url, json=data) as resp:
                if resp.status == 201:
                    _ = await resp.json()
                    logger.info(f"✓ State set for {entity_id}: {state}")
                    return {
                        "status": "success",
                        "entity_id": entity_id,
                        "new_state": state,
                    }
                else:
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"Set state failed: {e}")
            return {"status": "error", "message": str(e)}

    async def get_history(self, entity_id: str, days: int = 1) -> Dict[str, Any]:
        """Get state history for an entity."""
        await self.connect()
        try:
            url = f"{self.config.ha_url}/api/history/period/{entity_id}"
            async with self.session.get(url, params={"days": days}) as resp:
                if resp.status == 200:
                    history = await resp.json()
                    logger.info(f"Retrieved history for {entity_id} ({days} day(s))")
                    return {
                        "status": "success",
                        "entity_id": entity_id,
                        "history": history,
                    }
                else:
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"History retrieval failed: {e}")
            return {"status": "error", "message": str(e)}

    async def get_config(self) -> Dict[str, Any]:
        """Get Home Assistant configuration info."""
        await self.connect()
        try:
            async with self.session.get(f"{self.config.ha_url}/api/config") as resp:
                if resp.status == 200:
                    config = await resp.json()
                    return {
                        "status": "success",
                        "latitude": config.get("latitude"),
                        "longitude": config.get("longitude"),
                        "elevation": config.get("elevation"),
                        "timezone": config.get("timezone"),
                        "unit_system": config.get("unit_system", {}).get(
                            "name", "unknown"
                        ),
                    }
                else:
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"Config retrieval failed: {e}")
            return {"status": "error", "message": str(e)}


class HomeAssistantPlugin:
    """Home Assistant integration plugin."""

    def __init__(self, hub):
        """Initialize plugin."""
        self.hub = hub
        self.service: Optional[HomeAssistantService] = None
        logger.info("HomeAssistantPlugin initialized")

    async def setup(self):
        """Setup plugin on hub startup."""
        # Resolve config
        config = getattr(self.hub.config, "plugins", {}).get(
            "home_assistant_integration", {}
        )
        if isinstance(config, dict) and not config.get("enabled", False):
            logger.info("Home Assistant plugin disabled in config")
            return

        self.service = HomeAssistantService(
            config if isinstance(config, dict) else None
        )
        await self.service.connect()

        # Register all commands
        self.hub.register_command("ha_discover", self.service.discover_entities)
        self.hub.register_command("ha_call_service", self.service.call_service)
        self.hub.register_command("ha_get_state", self.service.get_state)
        self.hub.register_command("ha_set_state", self.service.set_state)
        self.hub.register_command("ha_get_history", self.service.get_history)
        self.hub.register_command("ha_get_config", self.service.get_config)

        logger.info("✓ Home Assistant plugin ready with 6 commands")

    async def teardown(self):
        """Cleanup on Hub shutdown."""
        if self.service:
            await self.service.disconnect()


def register(hub) -> HomeAssistantPlugin:
    """Plugin entry point."""
    return HomeAssistantPlugin(hub)
