"""
Enhanced ManagerHub with Guild Integration

This enhanced version of ManagerHub provides seamless integration with the new Guild system
while maintaining backward compatibility with existing code.
"""

from typing import Any, Dict, Optional
import os
from core.config import AASConfig, load_config
from loguru import logger

# Import Guild integration
try:
    from Guild.integration import GuildIntegration

    GUILD_AVAILABLE = True
except ImportError:
    GUILD_AVAILABLE = False
    logger.warning("Guild system not available - falling back to legacy mode")


class EnhancedManagerHub:
    """
    Enhanced ManagerHub with Guild system integration.

    Provides:
    - Seamless integration with new Guild system
    - Backward compatibility with existing code
    - Unified API for both old and new systems
    - Gradual migration path
    """

    def __init__(self, config: Optional[AASConfig] = None, enable_guild: bool = True):
        # Use load_config to handle environment variables and .env file properly
        self.config = config or load_config()
        self.enable_guild = enable_guild and GUILD_AVAILABLE

        # Legacy managers (existing system)
        self._task_manager = None
        self._guild_manager = None
        self._batch_manager = None
        self._database_manager = None
        self._workspace_manager = None
        self._collaboration_manager = None
        self._game_mode_manager = None
        self._maelstrom_heartbeat = None
        self._maelstrom_heartbeats = {}
        self._coordination_manager = None
        self._mimic_manager = None
        self._chimera_manager = None
        self._remote_access_manager = None
        self._merlin_manager = None
        self._event_bus = None
        self._plugin_manager = None
        self._plugin_runtime = None
        self._plugin_installer = None
        self._orchestrator = None
        self._integration_engine = None
        self._ipc_bridge = None

        # Guild integration
        self._guild_integration: Optional[GuildIntegration] = None
        self._guild_initialized = False

        logger.info(
            f"Enhanced ManagerHub initialized (Guild {'enabled' if self.enable_guild else 'disabled'})"
        )

    @classmethod
    def create(cls, config: Optional[AASConfig] = None, enable_guild: bool = True):
        """Factory method for creating enhanced hub"""
        return cls(config=config, enable_guild=enable_guild)

    async def initialize_guild(self) -> bool:
        """Initialize the Guild system"""
        if not self.enable_guild or self._guild_initialized:
            return self._guild_initialized

        try:
            self._guild_integration = GuildIntegration(hub=self)
            success = await self._guild_integration.initialize_guild()
            self._guild_initialized = success

            if success:
                logger.success("Guild system initialized successfully")
            else:
                logger.error("Failed to initialize Guild system")

            return success

        except Exception as e:
            logger.error(f"Failed to initialize Guild system: {e}")
            return False

    # Legacy property accessors (maintain backward compatibility)

    @property
    def tasks(self):
        """Access to task management (Guild-enhanced or legacy)"""
        if self._guild_integration:
            # Return Guild-integrated task interface
            return GuildTaskInterface(self._guild_integration)

        # Fallback to legacy task manager
        if self._task_manager is None:
            from core.task_manager import TaskManager

            self._task_manager = TaskManager(
                config=self.config,
                db=self.db,
                workspace=self.workspace_coordinator,
                artifacts=self.artifact_manager,
                batch=self.batch_manager,
                guild=self.guild_manager,
                ipc=self.ipc,
                ws=self.ws_manager,
            )
        return self._task_manager

    @property
    def batch_manager(self):
        """Access to batch management (Guild-enhanced or legacy)"""
        if self._guild_integration:
            return GuildBatchInterface(self._guild_integration)

        # Fallback to legacy batch manager
        if self._batch_manager is None:
            from core.batch_manager import BatchManager

            self._batch_manager = BatchManager(self.config, self.ws_manager)
        return self._batch_manager

    @property
    def ipc(self):
        """Project Maelstrom IPC Service"""
        if self._ipc_bridge is None:
            from core.ipc_server import BridgeService

            self._ipc_bridge = BridgeService(db_manager=self.db, hub=self)
        return self._ipc_bridge

    @property
    def workspace_coordinator(self):
        """Access to workspace coordination (Guild-enhanced or legacy)"""
        if self._guild_integration:
            return GuildWorkspaceInterface(self._guild_integration)

        # Fallback to legacy workspace coordinator
        if self._workspace_manager is None:
            from core.workspace_manager import WorkspaceCoordinator

            self._workspace_manager = WorkspaceCoordinator(workspace_root=".")
        return self._workspace_manager

    @property
    def agent_coordinator(self):
        """Access to agent coordination (Guild system)"""
        if self._guild_integration and self._guild_integration.guild_core:
            return self._guild_integration.guild_core.agent_coordinator
        return None

    @property
    def communication_hub(self):
        """Access to communication hub (Guild system)"""
        if self._guild_integration and self._guild_integration.guild_core:
            return self._guild_integration.guild_core.communication_hub
        return None

    # Legacy managers (unchanged for backward compatibility)

    @property
    def guild_manager(self):
        if self._guild_manager is None:
            from core.guild_manager import GuildManager

            self._guild_manager = GuildManager(config=self.config)
        return self._guild_manager

    @property
    def db(self):
        if self._database_manager is None:
            from core.db_manager import DatabaseManager

            db_path = os.getenv("AAS_DB_PATH", "artifacts/aas.db")
            self._database_manager = DatabaseManager(db_path=db_path)
            self._database_manager.create_tables()
        return self._database_manager

    @property
    def artifact_manager(self):
        if self._collaboration_manager is None:
            from core.artifact_manager import ArtifactManager

            self._collaboration_manager = ArtifactManager(
                base_dir=self.config.artifact_dir
            )
        return self._collaboration_manager

    @property
    def events(self):
        if self._event_bus is None:
            from core.event_bus import EventBus

            self._event_bus = EventBus()
        return self._event_bus

    @property
    def plugin_manager(self):
        if self._plugin_manager is None:
            from core.plugin_manager import PluginManager

            self._plugin_manager = PluginManager(self)
        return self._plugin_manager

    @property
    def orchestrator(self):
        if self._orchestrator is None:
            from core.orchestrator import WorkflowOrchestrator

            self._orchestrator = WorkflowOrchestrator(self)
        return self._orchestrator

    @property
    def integration_engine(self):
        if self._integration_engine is None:
            from core.automation.integration_engine import IntegrationEngine

            self._integration_engine = IntegrationEngine(self)
        return self._integration_engine

    # Guild-specific methods

    async def get_system_health(self) -> Dict[str, Any]:
        """Get comprehensive system health including Guild status"""
        health: Dict[str, Any] = {
            "guild_enabled": self.enable_guild,
            "guild_initialized": self._guild_initialized,
            "legacy_systems": {},
            "overall_status": "unknown",
        }

        # Get Guild system health
        if self._guild_integration:
            health["guild_system"] = await self._guild_integration.get_system_health()

        # Get legacy system health
        try:
            if hasattr(self, "_task_manager") and self._task_manager:
                health["legacy_systems"]["tasks"] = self._task_manager.get_status()

            if hasattr(self, "_batch_manager") and self._batch_manager:
                health["legacy_systems"]["batch"] = self._batch_manager.get_status()
        except Exception as e:
            health["legacy_systems"]["error"] = str(e)

        # Determine overall status
        if self._guild_initialized:
            health["overall_status"] = "enhanced"
        elif any(health["legacy_systems"].values()):
            health["overall_status"] = "legacy"
        else:
            health["overall_status"] = "degraded"

        return health

    async def migrate_to_guild(self) -> bool:
        """Migrate existing data to Guild system"""
        if not self._guild_integration:
            logger.error("Guild integration not available")
            return False

        return await self._guild_integration.migrate_to_guild()

    async def shutdown(self) -> None:
        """Shutdown all systems"""
        if self._guild_integration:
            await self._guild_integration.shutdown()

        # Shutdown legacy systems
        # (Add shutdown logic for legacy managers as needed)

        logger.info("Enhanced ManagerHub shutdown completed")


# Guild interface wrappers for backward compatibility


class GuildTaskInterface:
    """Wrapper that provides legacy TaskManager interface using Guild system"""

    def __init__(self, guild_integration: GuildIntegration):
        self.guild_integration = guild_integration

    async def claim_task(
        self, task_id: str = "next", agent_id: str = "default"
    ) -> Optional[dict]:
        """Legacy-compatible task claiming"""
        if task_id == "next":
            task_id = None
        return await self.guild_integration.claim_task(agent_id, task_id)

    async def complete_task(self, task_id: str, agent_id: str, result: dict) -> bool:
        """Legacy-compatible task completion"""
        return await self.guild_integration.complete_task(task_id, agent_id, result)

    async def create_task(
        self, title: str, description: str = "", priority: str = "medium"
    ) -> str:
        """Legacy-compatible task creation"""
        if self.guild_integration.guild_core:
            from Guild.task_director import TaskPriority

            priority_enum = TaskPriority(priority.lower())
            return await self.guild_integration.guild_core.task_director.create_task(
                title=title, description=description, priority=priority_enum
            )
        return ""

    def get_status(self) -> dict:
        """Legacy-compatible status retrieval"""
        if self.guild_integration.guild_core:
            # Convert Guild health to legacy format
            return {"status": "active", "system": "guild"}
        return {"status": "unavailable"}


class GuildBatchInterface:
    """Wrapper that provides legacy BatchManager interface using Guild system"""

    def __init__(self, guild_integration: GuildIntegration):
        self.guild_integration = guild_integration

    async def submit_batch(
        self, requests: list, description: str, metadata: dict = None
    ) -> str:
        """Legacy-compatible batch submission"""
        # Convert requests to task IDs (simplified)
        task_ids = [f"task-{i}" for i in range(len(requests))]
        return await self.guild_integration.submit_batch(task_ids, description) or ""

    def get_status(self) -> dict:
        """Legacy-compatible status retrieval"""
        if self.guild_integration.guild_core:
            return {"status": "active", "system": "guild"}
        return {"status": "unavailable"}


class GuildWorkspaceInterface:
    """Wrapper that provides legacy WorkspaceCoordinator interface using Guild system"""

    def __init__(self, guild_integration: GuildIntegration):
        self.guild_integration = guild_integration

    def find_duplicates(self) -> dict:
        """Legacy-compatible duplicate finding"""
        # This would integrate with Guild WorkspaceDirector
        return {}

    def cleanup_duplicates(self) -> dict:
        """Legacy-compatible duplicate cleanup"""
        # This would trigger Guild workspace cleanup
        return {"removed": 0, "saved_mb": 0.0}

    def generate_workspace_report(self) -> dict:
        """Legacy-compatible workspace reporting"""
        if self.guild_integration.guild_core and hasattr(
            self.guild_integration.guild_core, "workspace_director"
        ):
            # Convert Guild metrics to legacy format
            return {"status": "healthy", "system": "guild"}
        return {"status": "unavailable"}


# Backward compatibility alias
ManagerHub = EnhancedManagerHub
