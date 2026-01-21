"""Home Assistant Integration Plugin - REST API wrapper for smart home automation."""

from loguru import logger
from typing import Optional, Dict, Any
import aiohttp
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
    """Home Assistant API client."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize HA service with config dict or .env fallback."""
        if isinstance(config, dict):
            self.config = HAConfig(**config)
        else:
            self.config = HAConfig()
        
        self.session: Optional[aiohttp.ClientSession] = None
        logger.info(f"HomeAssistantService initialized: {self.config.ha_url}")

    async def connect(self):
        """Create aiohttp session."""
        if not self.session:
            self.session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self.config.ha_token}"}
            )
            logger.info("Connected to Home Assistant")

    async def disconnect(self):
        """Close aiohttp session."""
        if self.session:
            await self.session.close()
            self.session = None

    async def discover_entities(self) -> Dict[str, Any]:
        """Discover all entities from Home Assistant."""
        await self.connect()
        try:
            async with self.session.get(f"{self.config.ha_url}/api/states") as resp:
                if resp.status == 200:
                    entities = await resp.json()
                    logger.info(f"Discovered {len(entities)} entities")
                    return {"entities": entities, "status": "success"}
                else:
                    logger.error(f"HA API error: {resp.status}")
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"Discovery failed: {e}")
            return {"status": "error", "message": str(e)}

    async def call_service(self, domain: str, service: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Call a Home Assistant service."""
        await self.connect()
        try:
            url = f"{self.config.ha_url}/api/services/{domain}/{service}"
            async with self.session.post(url, json=data) as resp:
                result = await resp.json()
                logger.info(f"Service call {domain}.{service} completed")
                return {"status": "success", "result": result}
        except Exception as e:
            logger.error(f"Service call failed: {e}")
            return {"status": "error", "message": str(e)}

    async def get_state(self, entity_id: str) -> Dict[str, Any]:
        """Get current state of an entity."""
        await self.connect()
        try:
            async with self.session.get(f"{self.config.ha_url}/api/states/{entity_id}") as resp:
                if resp.status == 200:
                    state = await resp.json()
                    return {"status": "success", "state": state}
                else:
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"State retrieval failed: {e}")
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
        config = getattr(self.hub.config, 'plugins', {}).get('home_assistant_integration', {})
        if isinstance(config, dict) and not config.get('enabled', False):
            logger.info("Home Assistant plugin disabled in config")
            return

        self.service = HomeAssistantService(config if isinstance(config, dict) else None)
        await self.service.connect()

        # Register commands
        self.hub.register_command('ha_discover', self.service.discover_entities)
        self.hub.register_command('ha_call', self.service.call_service)
        self.hub.register_command('ha_state', self.service.get_state)
        
        logger.info("Home Assistant plugin ready")


def register(hub) -> HomeAssistantPlugin:
    """Plugin entry point."""
    return HomeAssistantPlugin(hub)
