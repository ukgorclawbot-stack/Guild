from typing import Optional
import os
import time
import contextlib
from loguru import logger
from core.config import AASConfig, load_config


class ManagerHub:
    """
    Central hub for initializing and accessing all AAS managers.
    Ensures consistent configuration and reduces boilerplate.

    Usage:
        hub = ManagerHub.create()
        hub.tasks.claim_task("AAS-123")
    """

    def __init__(self, config: Optional[AASConfig] = None):
        # Use load_config to handle environment variables and .env file properly
        self.config = config or load_config()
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
        self._health_cache = None
        self._health_cache_at = 0.0
        self._intelligence_coordinator = None
        self._plugin_mesh = None
        self._batch_optimizer = None
        self._contextual_intelligence = None
        self._agent_gateway = None

    @classmethod
    def create(cls, config: Optional[AASConfig] = None):
        """Factory method for creating hub"""
        return cls(config=config)

    @property
    def tasks(self):
        if self._task_manager is None:
            from core.task_manager import TaskManager

            self._task_manager = TaskManager(
                config=self.config,
                db=self.db,
                workspace=self.workspace,
                batch=self._batch_manager,
                ws=self.ws,
            )
            if self._batch_manager is not None:
                self._task_manager.batch_manager = self._batch_manager
        return self._task_manager

    @property
    def guild(self):
        """Deprecated: Use .tasks instead."""
        return self.tasks

    @property
    def batch_manager(self):
        if self._batch_manager is None:
            from core.batch_manager import BatchManager

            self._batch_manager = BatchManager(config=self.config, ws_manager=self.ws)
        if (
            self._task_manager is not None
            and getattr(self._task_manager, "batch_manager", None) is None
        ):
            self._task_manager.batch_manager = self._batch_manager
        return self._batch_manager

    @property
    def batch(self):
        return self.batch_manager

    @property
    def db(self):
        if self._database_manager is None:
            from core.db_manager import DatabaseManager

            db_path = os.getenv("AAS_DB_PATH", "artifacts/aas.db")
            self._database_manager = DatabaseManager(db_path=db_path)
            self._database_manager.create_tables()
        return self._database_manager

    @property
    def workspace(self):
        if self._workspace_manager is None:
            from core.workspace_manager import WorkspaceCoordinator

            self._workspace_manager = WorkspaceCoordinator(workspace_root=".")
        return self._workspace_manager

    @property
    def collaboration(self):
        if self._collaboration_manager is None:
            from core.collaboration_manager import AgentCollaborationManager

            self._collaboration_manager = AgentCollaborationManager(
                db=self.db, config=self.config
            )
        return self._collaboration_manager

    @property
    def plugins(self):
        """Lightweight plugin registry for discovery and UI/CLI surfaces."""
        if not hasattr(self, "_plugins"):
            from core.plugin_registry import get_plugin_registry

            self._plugins = get_plugin_registry()
        return self._plugins

    @property
    def ipc(self):
        """Project Maelstrom IPC Service"""
        from core.ipc_server import BridgeService

        return BridgeService(db_manager=self.db)

    @property
    def grpc(self):
        """Hub gRPC Service"""
        try:
            from core.grpc_service import HubServiceHandler

            return HubServiceHandler(hub_manager=self)
        except (ImportError, AttributeError, NameError):
            return None
        except Exception:
            return None

    @property
    def health_aggregator(self):
        if not hasattr(self, "_health_aggregator"):
            from core.health_manager import HealthAggregator
            from pathlib import Path

            def task_stats():
                try:
                    if not self.tasks or not self.tasks.guild:
                        return {}
                    _, tasks, _ = self.tasks.guild.parse_board()
                    queued = sum(1 for t in tasks if t.get("status") == "queued")
                    in_progress = sum(
                        1 for t in tasks if t.get("status") == "In Progress"
                    )
                    done = sum(1 for t in tasks if t.get("status") == "Done")
                    return {
                        "queued": queued,
                        "in_progress": in_progress,
                        "done": done,
                        "total": len(tasks),
                    }
                except Exception:
                    return {}

            def workspace_info():
                try:
                    artifacts_root = Path("artifacts")
                    large_files = []
                    max_results = 5
                    threshold_mb = 200
                    for root, _, files in os.walk(artifacts_root):
                        for name in files:
                            path = Path(root) / name
                            try:
                                size_mb = path.stat().st_size / (1024 * 1024)
                            except Exception:
                                continue
                            if size_mb >= threshold_mb:
                                large_files.append(
                                    {"path": str(path), "size_mb": round(size_mb, 2)}
                                )
                                if len(large_files) >= max_results:
                                    break
                        if len(large_files) >= max_results:
                            break
                    return {
                        "large_files": large_files,
                        "large_files_count": len(large_files),
                    }
                except Exception:
                    return {}

            def plugin_info():
                try:
                    plugins = self.plugins
                    return {"count": len(plugins)}
                except Exception:
                    return {}

            def batch_info():
                try:
                    if not self.batch_manager:
                        return {"enabled": False}
                    return {
                        "enabled": True,
                        "auto_monitor": self.config.batch_auto_monitor,
                    }
                except Exception:
                    return {}

            self._health_aggregator = HealthAggregator(
                db_manager=self.db,
                task_stats_provider=task_stats,
                workspace_provider=workspace_info,
                plugin_provider=plugin_info,
                batch_provider=batch_info,
            )
        return self._health_aggregator

    @property
    def ws(self):
        """WebSocket manager (if set)"""
        return getattr(self, "_ws", None)

    @ws.setter
    def ws(self, value):
        self._ws = value
        if self._task_manager is not None:
            self._task_manager.ws = value
        if self._batch_manager is not None:
            self._batch_manager.ws_manager = value
        if self._event_bus is not None:
            self._event_bus.set_ws_manager(value)

    @property
    def events(self):
        """Event bus for capability-agnostic messaging."""
        if self._event_bus is None:
            from core.presets import monitoring_bundle

            context = monitoring_bundle.create_context(service="aas-hub")
            monitoring_bundle.configure_event_bus(context, ws_manager=self.ws)
            self._event_bus = context.event_bus
        return self._event_bus

    @property
    def plugin_manager(self):
        """Capability-aware plugin lifecycle manager (scaffolding)."""
        if self._plugin_manager is None:
            from core.plugin_manager import PluginManager

            self._plugin_manager = PluginManager(hub=self)
        return self._plugin_manager

    @property
    def plugin_runtime(self):
        """Out-of-process plugin runtime manager (venv + runner)."""
        if self._plugin_runtime is None:
            from core.plugin_runtime import PluginRuntimeManager

            self._plugin_runtime = PluginRuntimeManager(
                hub=self, installer=self.plugin_installer
            )
            self._plugin_runtime.configure_auto_updates(
                enabled=self.config.plugin_auto_update,
                interval=self.config.plugin_update_interval_sec,
            )
        return self._plugin_runtime

    @property
    def plugin_installer(self):
        if self._plugin_installer is None:
            from core.plugin_installer import PluginInstaller

            self._plugin_installer = PluginInstaller()
        return self._plugin_installer

    @property
    def orchestrator(self):
        """Workflow orchestrator with resilience primitives."""
        if self._orchestrator is None:
            from core.orchestrator import WorkflowOrchestrator

            self._orchestrator = WorkflowOrchestrator(hub=self)
        return self._orchestrator

    @property
    def integration_engine(self):
        """Automation integration engine for goal-to-batch scaffolding."""
        if self._integration_engine is None:
            from core.automation.integration_engine import IntegrationEngine

            self._integration_engine = IntegrationEngine(hub=self)
        return self._integration_engine

    @property
    def patch(self):
        if not hasattr(self, "_patch_manager"):
            from core.patch_manager import PatchManager

            self._patch_manager = PatchManager(hub=self)
        return self._patch_manager

    @property
    def game_mode(self):
        """Game Mode manager for on-demand Maelstrom/game automation lifecycle."""
        if self._game_mode_manager is None:
            from core.game_mode import GameModeManager

            self._game_mode_manager = GameModeManager(hub=self)
        return self._game_mode_manager

    @property
    def coordination(self):
        if self._coordination_manager is None:
            return None
        return self._coordination_manager

    @property
    def mimic(self):
        """The Mimic (Blue Mage) Manager for feature adaptation (Production Ready)."""
        if self._mimic_manager is None:
            from core.mimic_manager import MimicManager

            self._mimic_manager = MimicManager(config=self.config)
        return self._mimic_manager

    @property
    def chimera(self):
        """The Chimera Manager for hybrid feature synthesis (Production Ready)."""
        if self._chimera_manager is None:
            from core.chimera_manager import ChimeraManager

            self._chimera_manager = ChimeraManager(config=self.config)
        return self._chimera_manager

    @property
    def remote_access(self):
        """Remote access audit and planning helper."""
        if self._remote_access_manager is None:
            from core.remote_access_manager import RemoteAccessManager
            from pathlib import Path

            self._remote_access_manager = RemoteAccessManager(workspace_root=Path.cwd())
        return self._remote_access_manager

    @property
    def merlin(self):
        """Merlin process lifecycle manager."""
        if self._merlin_manager is None:
            from core.merlin_manager import MerlinManager
            from pathlib import Path

            self._merlin_manager = MerlinManager(workspace_root=Path.cwd())
        return self._merlin_manager

    def set_maelstrom_heartbeat(self, payload: dict) -> None:
        client_id = self._extract_maelstrom_client_id(payload)
        if client_id:
            self._maelstrom_heartbeats[client_id] = payload
        self._maelstrom_heartbeat = payload

    def get_maelstrom_heartbeat(
        self, client_id: Optional[str] = None
    ) -> Optional[dict]:
        if client_id:
            return self._maelstrom_heartbeats.get(client_id)
        return self._maelstrom_heartbeat

    def _extract_maelstrom_client_id(self, payload: dict) -> Optional[str]:
        try:
            return payload.get("clientId") or payload.get("client_id")
        except AttributeError:
            return None

    def get_maelstrom_status(self) -> dict:
        return {
            "status": "online" if self._maelstrom_heartbeat else "offline",
            "last_heartbeat": (
                self._maelstrom_heartbeat.get("heartbeatAt")
                if self._maelstrom_heartbeat
                else None
            ),
        }

    def validate_all(self) -> dict:
        """Validate critical managers and configuration."""
        return {"config": bool(self.config)}

    def get_health_summary(self) -> dict:
        """Return high-level health summary."""
        try:
            return self.health_aggregator.scan()
        except Exception:
            return {
                "timestamp": None,
                "overall_status": "unknown",
                "managers": {"config": bool(self.config)},
            }

    def refresh_health_cache(self) -> dict:
        """Refresh cached health summary."""
        summary = self.get_health_summary()
        self._health_cache = summary
        self._health_cache_at = time.time()
        return summary

    def get_health_cache(self, max_age: float = 10.0):
        """Return cached health summary and cache metadata."""
        if self._health_cache is None:
            return None, 0.0, False
        age = time.time() - self._health_cache_at
        return self._health_cache, age, age <= max_age

    def get_health_summary_cached(self, max_age: float = 10.0) -> dict:
        """Return cached summary when fresh, otherwise refresh it."""
        cached, _, fresh = self.get_health_cache(max_age=max_age)
        if cached is not None and fresh:
            return cached
        return self.refresh_health_cache()

    @property
    def intelligence(self):
        """Intelligence Coordinator - Makes all components work together smartly."""
        if self._intelligence_coordinator is None:
            from core.intelligence_coordinator import IntelligenceCoordinator

            self._intelligence_coordinator = IntelligenceCoordinator(hub=self)
        return self._intelligence_coordinator

    @property
    def plugin_mesh(self):
        """Plugin Intelligence Mesh - Enables plugins to discover and collaborate."""
        if self._plugin_mesh is None:
            from core.plugin_intelligence_mesh import PluginIntelligenceMesh

            self._plugin_mesh = PluginIntelligenceMesh(hub=self)

            # Auto-register existing plugins
            self._auto_register_plugins_in_mesh()

        return self._plugin_mesh

    @property
    def plugin_communication_hub(self):
        """Plugin Communication Hub - Manages inter-plugin communication and coordination."""
        if not hasattr(self, "_plugin_communication_hub"):
            from meta_learning.orchestration.core.plugin_communication_hub import (
                PluginCommunicationHub,
            )
            from plugins.enhanced_plugin_system import EnhancedPluginConfig

            # Create configuration for the communication hub
            # EnhancedPluginConfig doesn't have a get() method, so we'll extend it
            config = EnhancedPluginConfig()

            # Store hub-specific settings in a dict that will be accessed via get()
            hub_settings = {
                "max_message_queue_size": 10000,
                "message_ttl_seconds": 300,
                "enable_capability_fusion": True,
                "enable_mystical_sharing": True,
                "enable_intelligent_routing": True,
                "fusion_threshold": 0.7,
            }

            # Monkey-patch a get() method onto the config instance
            def get_method(key, default=None):
                return hub_settings.get(key, default)

            config.get = get_method  # type: ignore

            self._plugin_communication_hub = PluginCommunicationHub(config)

            # Initialize the communication hub asynchronously
            # Note: This will be properly initialized when the Hub starts
            self._communication_hub_initialized = False

        return self._plugin_communication_hub

    @property
    def evolution_controller(self):
        """Evolution Controller - Recursive self-improvement system for the orchestration."""
        if not hasattr(self, "_evolution_controller"):
            from meta_learning.orchestration.core.evolution_controller import (
                EvolutionController,
            )

            # Evolution controller configuration
            evolution_config = {
                "evolution_enabled": True,
                "evolution_interval_hours": 24,
                "min_improvement_threshold": 0.05,
                "max_concurrent_optimizations": 3,
                "safety_threshold": 0.9,  # Don't apply changes that decrease performance below 90% of baseline
                "rollback_enabled": True,
                "human_approval_required": False,  # For autonomous operation
            }

            self._evolution_controller = EvolutionController(evolution_config)
            self._evolution_controller_initialized = False

        return self._evolution_controller

    @property
    def integration_layer(self):
        """Enhanced Plugin Integration Layer - Revolutionary cross-plugin capability fusion."""
        if not hasattr(self, "_integration_layer"):
            from plugins.enhanced_plugin_system import EnhancedPluginConfig

            # Create configuration for integration layer
            integration_config = EnhancedPluginConfig()

            # Integration layer settings
            integration_settings = {
                "max_concurrent_enhancements": 5,
                "default_intelligence_level": "advanced",
                "enable_pattern_sharing": True,
                "cache_ttl_hours": 24,
                "evolution_interval_hours": 24,
                "min_performance_threshold": 0.1,
                "max_concurrent_evolutions": 3,
                "enable_continuous_evolution": False,
                "analysis_depth": "comprehensive",
                "min_potential_score": 0.5,
                "max_concurrent_analyses": 3,
                "optimization_interval_hours": 6,
                "min_improvement_threshold": 0.05,
                "max_concurrent_optimizations": 3,
                "min_synergy_score": 0.7,
            }

            # Add get() method to config
            def get_method(key, default=None):
                return integration_settings.get(key, default)

            integration_config.get = get_method  # type: ignore

            # Create integration layer components as a namespace object
            class IntegrationLayer:
                """Container for all integration layer components"""

                def __init__(self, config):
                    self.config = config
                    self._components_initialized = False
                    self._mimic_discovery = None
                    self._chimera_evolution = None
                    self._zyte_analyzer = None
                    self._ml_optimizer = None
                    self._fusion_engine = None

                @property
                def mimic_discovery(self):
                    """Mimic Enhanced Discovery component"""
                    if self._mimic_discovery is None:
                        from meta_learning.orchestration.integration.mimic_enhanced_discovery import (
                            MimicEnhancedDiscovery,
                        )

                        self._mimic_discovery = MimicEnhancedDiscovery(self.config)
                    return self._mimic_discovery

                @property
                def chimera_evolution(self):
                    """Chimera Powered Evolution component"""
                    if self._chimera_evolution is None:
                        from meta_learning.orchestration.integration.chimera_powered_evolution import (
                            ChimeraPoweredEvolution,
                        )

                        self._chimera_evolution = ChimeraPoweredEvolution(self.config)
                    return self._chimera_evolution

                @property
                def zyte_analyzer(self):
                    """Zyte Repository Analyzer component"""
                    if self._zyte_analyzer is None:
                        from meta_learning.orchestration.integration.zyte_repository_analyzer import (
                            ZyteRepositoryAnalyzer,
                        )

                        self._zyte_analyzer = ZyteRepositoryAnalyzer(self.config)
                    return self._zyte_analyzer

                @property
                def ml_optimizer(self):
                    """Meta-Learning Plugin Optimizer component"""
                    if self._ml_optimizer is None:
                        from meta_learning.orchestration.integration.meta_learning_plugin_optimizer import (
                            MetaLearningPluginOptimizer,
                        )

                        self._ml_optimizer = MetaLearningPluginOptimizer(self.config)
                    return self._ml_optimizer

                @property
                def fusion_engine(self):
                    """Capability Fusion Engine component"""
                    if self._fusion_engine is None:
                        from meta_learning.orchestration.integration.meta_learning_plugin_optimizer import (
                            CapabilityFusionEngine,
                        )

                        self._fusion_engine = CapabilityFusionEngine(self.config)
                    return self._fusion_engine

                def get_all_components(self):
                    """Get all integration layer components"""
                    return {
                        "mimic_discovery": self.mimic_discovery,
                        "chimera_evolution": self.chimera_evolution,
                        "zyte_analyzer": self.zyte_analyzer,
                        "ml_optimizer": self.ml_optimizer,
                        "fusion_engine": self.fusion_engine,
                    }

            self._integration_layer = IntegrationLayer(integration_config)
            self._integration_layer_initialized = False

        return self._integration_layer

    def _auto_register_plugins_in_mesh(self):
        """Automatically register existing plugins in the intelligence mesh."""
        try:
            # Get existing plugins from plugin manager
            if hasattr(self, "_plugin_manager") and self._plugin_manager:
                for name, record in self._plugin_manager._registry.items():
                    if record.instance and record.state.value in ["loaded", "running"]:
                        self._plugin_mesh.register_plugin(
                            plugin_name=name, plugin_instance=record.instance
                        )
        except Exception as e:
            logger.debug(f"Failed to auto-register plugins in mesh: {e}")

    @property
    def batch_optimizer(self):
        """Predictive Batch Optimizer - Makes batch processing intelligently optimized."""
        if self._batch_optimizer is None:
            from core.predictive_batch_optimizer import PredictiveBatchOptimizer

            self._batch_optimizer = PredictiveBatchOptimizer(
                hub=self, config=self.config
            )
        return self._batch_optimizer

    @property
    def contextual_intelligence(self):
        """Contextual Intelligence - Provides environmental and situational awareness."""
        if self._contextual_intelligence is None:
            from core.contextual_intelligence import ContextualIntelligence

            self._contextual_intelligence = ContextualIntelligence(
                hub=self, config=self.config
            )
        return self._contextual_intelligence

    @property
    def agent_gateway(self):
        if self._agent_gateway is None:
            if not getattr(self.config, "agent_gateway_enabled", False):
                return None
            from core.agent_gateway import AgentGateway

            self._agent_gateway = AgentGateway(hub=self, config=self.config)
        return self._agent_gateway

    async def shutdown(self) -> None:
        """Gracefully shutdown active managers without instantiating new ones."""
        # Shutdown plugin communication hub first (to notify all plugins)
        if hasattr(self, "_plugin_communication_hub"):
            with contextlib.suppress(Exception):
                await self._plugin_communication_hub.shutdown()

        if self._task_manager is not None:
            with contextlib.suppress(Exception):
                await self._task_manager.stop_worker()
        if self._plugin_runtime is not None:
            with contextlib.suppress(Exception):
                await self._plugin_runtime.shutdown()
        if self._plugin_manager is not None:
            with contextlib.suppress(Exception):
                await self._plugin_manager.stop_all()
        if self._game_mode_manager is not None:
            with contextlib.suppress(Exception):
                if (
                    getattr(self._game_mode_manager, "_state", None)
                    and self._game_mode_manager._state.name == "ACTIVE"
                ):
                    await self._game_mode_manager.exit(reason="shutdown")
        if self._merlin_manager is not None:
            with contextlib.suppress(Exception):
                self._merlin_manager.stop(force=False)
        if self._database_manager is not None:
            with contextlib.suppress(Exception):
                self._database_manager.shutdown()
        if self._agent_gateway is not None:
            with contextlib.suppress(Exception):
                await self._agent_gateway.shutdown()
        logger.info("ManagerHub shutdown completed")

    async def initialize_communication_hub(self) -> bool:
        """Initialize the plugin communication hub."""
        try:
            # Access the hub to create it if needed
            hub = self.plugin_communication_hub

            if not self._communication_hub_initialized:
                await hub._plugin_initialize()
                self._communication_hub_initialized = True
                logger.success("✅ Plugin Communication Hub initialized")
                return True
            return False  # Already initialized
        except Exception as e:
            logger.error(f"❌ Failed to initialize Plugin Communication Hub: {e}")
            return False

    async def initialize_evolution_controller(self) -> bool:
        """Initialize the evolution controller for recursive self-improvement."""
        try:
            # Access the controller to create it if needed
            controller = self.evolution_controller

            if not self._evolution_controller_initialized:
                # Evolution controller is ready once instantiated
                self._evolution_controller_initialized = True
                logger.success("✅ Evolution Controller initialized")
                logger.info(
                    f"📊 Evolution config: enabled={controller.evolution_enabled}, "
                    f"interval={controller.evolution_interval_hours}h, "
                    f"threshold={controller.min_improvement_threshold}"
                )
                return True
            return False  # Already initialized
        except Exception as e:
            logger.error(f"❌ Failed to initialize Evolution Controller: {e}")
            return False

    async def start_evolution_cycle(self) -> Optional[str]:
        """Start a new evolution cycle for system self-improvement."""
        try:
            if not self._evolution_controller_initialized:
                await self.initialize_evolution_controller()

            cycle_id = await self.evolution_controller.start_evolution_cycle()
            return cycle_id
        except Exception as e:
            logger.error(f"❌ Evolution cycle failed: {e}")
            return None

    async def initialize_integration_layer(self) -> bool:
        """Initialize the Enhanced Plugin Integration Layer."""
        try:
            # Access the integration layer to create it if needed
            layer = self.integration_layer

            if not self._integration_layer_initialized:
                # Initialize all components
                components = layer.get_all_components()

                for name, component in components.items():
                    await component.initialize()
                    logger.info(f"✅ Initialized {name}")

                self._integration_layer_initialized = True
                logger.success("✅ Enhanced Plugin Integration Layer initialized")
                logger.info(
                    "📊 Integration layer ready with 5 components: "
                    "Mimic Discovery, Chimera Evolution, Zyte Analyzer, ML Optimizer, Fusion Engine"
                )
                return True
            return False  # Already initialized
        except Exception as e:
            logger.error(f"❌ Failed to initialize Integration Layer: {e}")
            return False

    async def start_integration_layer(self) -> bool:
        """Start all components of the integration layer."""
        try:
            if not self._integration_layer_initialized:
                await self.initialize_integration_layer()

            # Start all components
            components = self.integration_layer.get_all_components()

            for name, component in components.items():
                await component.start()
                logger.info(f"🚀 Started {name}")

            logger.success("🚀 Enhanced Plugin Integration Layer started")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to start Integration Layer: {e}")
            return False
