"""
Unified Plugin System for AAS

This system creates a unified approach to plugin development that:
1. Makes all plugins intelligent and communicative by default
2. Provides automatic Git integration through Mimic/Chimera
3. Prevents fragmentation like what happened to Game_Automation
4. Ensures all plugins are compatible with the intelligence mesh
5. Streamlines plugin development with standardized patterns

Key Features:
- Unified Plugin Base with automatic intelligence integration
- Git repository integration through Mimic/Chimera synthesis
- Automatic capability discovery and mesh registration
- Standardized plugin lifecycle and communication
- Built-in collaboration and workflow capabilities
- Intelligent plugin scaffolding and code generation
"""

import importlib.util
import json
from abc import abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any
from loguru import logger

from core.intelligent_plugin_base import IntelligentPluginBase, PluginCapability
from core.plugin_intelligence_mesh import CollaborationType

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class PluginType(Enum):
    """Types of plugins in the unified system."""

    AUTOMATION = "automation"
    INTELLIGENCE = "intelligence"
    INTEGRATION = "integration"
    UTILITY = "utility"
    MIMIC = "mimic"
    CHIMERA = "chimera"


class PluginStatus(Enum):
    """Plugin lifecycle status."""

    UNINITIALIZED = "uninitialized"
    INITIALIZING = "initializing"
    READY = "ready"
    RUNNING = "running"
    ERROR = "error"
    DISABLED = "disabled"


@dataclass
class PluginManifest:
    """Unified plugin manifest structure."""

    name: str
    version: str
    description: str
    plugin_type: PluginType
    capabilities: List[str]
    dependencies: List[str] = field(default_factory=list)
    git_repository: Optional[str] = None
    mimic_source: Optional[str] = None
    chimera_parents: List[str] = field(default_factory=list)
    author: str = "AAS"
    entry_point: str = "plugin.py"
    config_schema: Dict[str, Any] = field(default_factory=dict)
    intelligence_enabled: bool = True
    mesh_integration: bool = True
    hive: str = "aas"
    visibility: str = "global"
    exports: List[str] = field(default_factory=list)
    kernel: Optional[str] = None


class UnifiedPluginBase(IntelligentPluginBase):
    """
    Unified base class for all AAS plugins.

    This class combines the best features from all existing plugin systems:
    - Intelligence mesh integration from IntelligentPluginBase
    - Performance optimization from EnhancedPluginSystem
    - Git integration through Mimic/Chimera
    - Standardized lifecycle management
    """

    def __init__(self, manifest: PluginManifest, hub=None):
        """Initialize unified plugin."""
        super().__init__(manifest.name, hub)
        self.manifest = manifest
        self.status = PluginStatus.UNINITIALIZED
        self.config: Dict[str, Any] = {}

        # Performance tracking
        self._start_time: Optional[datetime] = None
        self._metrics: Dict[str, Any] = {
            "operations_count": 0,
            "success_count": 0,
            "error_count": 0,
            "avg_response_time": 0.0,
        }

        # Git integration
        self._git_manager: Optional["GitPluginManager"] = None

        logger.info(
            f"🔌 Unified plugin {manifest.name} ({manifest.plugin_type.value}) initialized"
        )

    async def initialize(self) -> bool:
        """Initialize the plugin with full intelligence integration."""
        if self.status != PluginStatus.UNINITIALIZED:
            return True

        self.status = PluginStatus.INITIALIZING

        try:
            # Initialize intelligence mesh integration
            if self.manifest.intelligence_enabled:
                self.initialize_mesh_integration()

            # Initialize Git integration if specified
            if self.manifest.git_repository:
                await self._initialize_git_integration()

            # Plugin-specific initialization
            await self._plugin_initialize()

            self.status = PluginStatus.READY
            logger.success(f"✅ Plugin {self.name} initialized successfully")
            return True

        except Exception as e:
            self.status = PluginStatus.ERROR
            logger.error(f"❌ Plugin {self.name} initialization failed: {e}")
            return False

    async def start(self) -> bool:
        """Start the plugin."""
        if self.status != PluginStatus.READY:
            if not await self.initialize():
                return False

        try:
            self._start_time = datetime.now()
            await self._plugin_start()
            self.status = PluginStatus.RUNNING

            # Broadcast plugin started event
            if self.hub and hasattr(self.hub, "events"):
                await self.hub.events.publish(
                    "plugin_started",
                    {"plugin": self.name, "type": self.manifest.plugin_type.value},
                    source_component="unified_plugin_system",
                )

            logger.success(f"🚀 Plugin {self.name} started")
            return True

        except Exception as e:
            self.status = PluginStatus.ERROR
            logger.error(f"❌ Plugin {self.name} start failed: {e}")
            return False

    async def stop(self) -> bool:
        """Stop the plugin."""
        if self.status != PluginStatus.RUNNING:
            return True

        try:
            await self._plugin_stop()
            self.status = PluginStatus.READY

            # Broadcast plugin stopped event
            if self.hub and hasattr(self.hub, "events"):
                await self.hub.events.publish(
                    "plugin_stopped",
                    {"plugin": self.name},
                    source_component="unified_plugin_system",
                )

            logger.info(f"⏹️ Plugin {self.name} stopped")
            return True

        except Exception as e:
            self.status = PluginStatus.ERROR
            logger.error(f"❌ Plugin {self.name} stop failed: {e}")
            return False

    def get_capabilities(self) -> List[PluginCapability]:
        """Get plugin capabilities for mesh integration."""
        capabilities = []

        for cap_name in self.manifest.capabilities:
            # Map capability names to PluginCapability objects
            capability = PluginCapability(
                name=cap_name,
                description=f"{cap_name} capability for {self.name}",
                input_types=["any"],
                output_types=["any"],
                collaboration_types=[CollaborationType.REQUEST_RESPONSE],
            )
            capabilities.append(capability)

        return capabilities

    async def execute_capability(
        self,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
        step: Optional[int] = None,
    ) -> Any:
        """Execute a specific capability."""
        start_time = datetime.now()

        try:
            # Track operation
            self._metrics["operations_count"] += 1

            # Execute capability-specific logic
            capability_name = context.get("capability") or context.get(
                "capability_name"
            )
            if capability_name is None and isinstance(data, dict):
                capability_name = data.get("capability") or data.get("capability_name")
            if capability_name is None and self.manifest.capabilities:
                capability_name = self.manifest.capabilities[0]
            if capability_name is None:
                raise ValueError("Capability name is required to execute this plugin.")
            result = await self._execute_capability_impl(
                capability_name, data, context, workflow_id
            )

            # Track success
            self._metrics["success_count"] += 1
            self._update_response_time(start_time)

            return result

        except Exception as e:
            # Track error
            self._metrics["error_count"] += 1
            self._update_response_time(start_time)

            logger.error(f"❌ Capability {capability_name} failed in {self.name}: {e}")
            raise

    def get_status(self) -> Dict[str, Any]:
        """Get comprehensive plugin status."""
        uptime = None
        if self._start_time:
            uptime = (datetime.now() - self._start_time).total_seconds()

        return {
            "name": self.name,
            "type": self.manifest.plugin_type.value,
            "version": self.manifest.version,
            "status": self.status.value,
            "uptime_seconds": uptime,
            "capabilities": self.manifest.capabilities,
            "metrics": self._metrics,
            "git_repository": self.manifest.git_repository,
            "intelligence_enabled": self.manifest.intelligence_enabled,
            "mesh_connected": self._context.mesh_available,
            "active_collaborations": len(self._active_collaborations),
        }

    # Abstract methods for plugin implementations

    @abstractmethod
    async def _plugin_initialize(self) -> None:
        """Plugin-specific initialization logic."""

    @abstractmethod
    async def _plugin_start(self) -> None:
        """Plugin-specific start logic."""

    @abstractmethod
    async def _plugin_stop(self) -> None:
        """Plugin-specific stop logic."""

    @abstractmethod
    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        """Plugin-specific capability execution."""

    # Private methods

    async def _initialize_git_integration(self):
        """Initialize Git integration for the plugin."""
        if not self.manifest.git_repository:
            return

        try:
            self._git_manager = GitPluginManager(
                plugin_name=self.name,
                repository_url=self.manifest.git_repository,
                hub=self.hub,
            )
            await self._git_manager.initialize()

            logger.info(f"🔗 Git integration initialized for {self.name}")

        except Exception as e:
            logger.warning(f"Git integration failed for {self.name}: {e}")

    def _update_response_time(self, start_time: datetime):
        """Update average response time metric."""
        duration = (datetime.now() - start_time).total_seconds()
        current_avg = self._metrics["avg_response_time"]
        operations = self._metrics["operations_count"]

        # Calculate new average
        self._metrics["avg_response_time"] = (
            current_avg * (operations - 1) + duration
        ) / operations


class GitPluginManager(LifecycleStateMixin):
    """
    Manages Git integration for plugins through Mimic/Chimera.

    This class handles:
    - Repository cloning and updates
    - Feature extraction through Mimic
    - Plugin synthesis through Chimera
    - Automatic capability discovery
    """

    def __init__(self, plugin_name: str, repository_url: str, hub=None):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.plugin_name = plugin_name
        self.repository_url = repository_url
        self.hub = hub
        self.local_path: Optional[Path] = None
        self._mimic_manager = None
        self._chimera_manager = None
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        payload = (
            StatusPayloadBuilder(service_name="GitPluginManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("plugin_name", self.plugin_name)
            .with_metric("repository_configured", bool(self.repository_url))
            .with_metric("local_path_set", self.local_path is not None)
            .build()
        )
        payload["type"] = "GitPluginManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "repository_url_configured": bool(self.repository_url),
            "plugin_name_valid": bool(self.plugin_name),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"GitPluginManager plugin={self.plugin_name}",
            checks=checks,
        )

    async def initialize(self):
        """Initialize Git integration."""
        try:
            # Get Mimic and Chimera managers from hub
            if self.hub:
                self._mimic_manager = getattr(self.hub, "mimic", None)
                self._chimera_manager = getattr(self.hub, "chimera", None)

            # Clone or update repository
            await self._ensure_repository()

            # Analyze repository for features
            await self._analyze_repository()

        except Exception as e:
            logger.error(f"Git integration initialization failed: {e}")
            raise

    async def _ensure_repository(self):
        """Ensure repository is cloned and up to date."""
        repo_name = self.repository_url.split("/")[-1].replace(".git", "")
        self.local_path = Path(f"temp/git_plugins/{self.plugin_name}_{repo_name}")

        if self.local_path.exists():
            # Update existing repository
            await self._update_repository()
        else:
            # Clone repository
            await self._clone_repository()

    async def _clone_repository(self):
        """Clone the Git repository."""
        import subprocess

        self.local_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            subprocess.run(
                [
                    "git",
                    "clone",
                    "--depth",
                    "1",
                    self.repository_url,
                    str(self.local_path),
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            logger.info(f"📥 Cloned {self.repository_url} for {self.plugin_name}")

        except subprocess.CalledProcessError as e:
            logger.error(f"Git clone failed: {e.stderr}")
            raise

    async def _update_repository(self):
        """Update the existing repository."""
        import subprocess

        try:
            subprocess.run(
                ["git", "pull"],
                cwd=self.local_path,
                capture_output=True,
                text=True,
                check=True,
            )

            logger.info(f"🔄 Updated repository for {self.plugin_name}")

        except subprocess.CalledProcessError as e:
            logger.warning(f"Git pull failed: {e.stderr}")

    async def _analyze_repository(self):
        """Analyze repository and extract features through Mimic."""
        if not self._mimic_manager or not self.local_path:
            return

        try:
            # Use Mimic to analyze the repository
            analysis_result = await self._mimic_manager.analyze_git_repo(
                self.repository_url
            )

            if analysis_result.get("status") == "success":
                logger.info(f"🔍 Repository analysis completed for {self.plugin_name}")

        except Exception as e:
            logger.error(f"Repository analysis failed: {e}")


class UnifiedPluginManager(LifecycleStateMixin):
    """
    Central manager for the unified plugin system.

    Handles:
    - Plugin discovery and loading
    - Lifecycle management
    - Intelligence mesh coordination
    - Git integration orchestration
    - Plugin synthesis through Mimic/Chimera
    """

    def __init__(self, hub=None):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.hub = hub
        self.plugins: Dict[str, UnifiedPluginBase] = {}
        self.plugin_configs: Dict[str, Dict[str, Any]] = {}
        self.plugin_directory = Path("plugins")
        self._transition_state(LifecycleState.RUNNING)
        logger.info("🎯 Unified Plugin Manager initialized")

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        running = len(
            [p for p in self.plugins.values() if p.status == PluginStatus.RUNNING]
        )
        payload = (
            StatusPayloadBuilder(service_name="UnifiedPluginManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("total_plugins", len(self.plugins))
            .with_metric("running_plugins", running)
            .with_metric("plugin_directory", str(self.plugin_directory))
            .build()
        )
        payload["type"] = "UnifiedPluginManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "plugin_registry_accessible": isinstance(self.plugins, dict),
            "plugin_directory_configured": self.plugin_directory is not None,
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"UnifiedPluginManager total_plugins={len(self.plugins)}",
            checks=checks,
        )

    async def discover_plugins(self) -> List[PluginManifest]:
        """Discover all plugins in the plugin directory."""
        manifests = []

        for plugin_dir in self.plugin_directory.iterdir():
            if not plugin_dir.is_dir() or plugin_dir.name.startswith("."):
                continue

            manifest_path = plugin_dir / "manifest.json"
            if manifest_path.exists():
                try:
                    manifest = await self._load_manifest(manifest_path)
                    manifests.append(manifest)
                except Exception as e:
                    logger.error(f"Failed to load manifest for {plugin_dir.name}: {e}")

        logger.info(f"🔍 Discovered {len(manifests)} plugins")
        return manifests

    async def load_plugin(
        self, manifest: PluginManifest
    ) -> Optional[UnifiedPluginBase]:
        """Load a plugin from its manifest."""
        try:
            # Import plugin module
            plugin_path = self.plugin_directory / manifest.name / manifest.entry_point

            if not plugin_path.exists():
                logger.error(f"Plugin entry point not found: {plugin_path}")
                return None

            # Dynamic import
            spec = importlib.util.spec_from_file_location(
                f"plugin_{manifest.name}", plugin_path
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Get plugin class
            plugin_class = getattr(module, "Plugin", None)
            if not plugin_class:
                logger.error(f"Plugin class not found in {manifest.name}")
                return None

            # Create plugin instance
            plugin = plugin_class(manifest, self.hub)

            # Initialize plugin
            if await plugin.initialize():
                self.plugins[manifest.name] = plugin

                # Register with communication hub if available
                if self.hub and hasattr(self.hub, "plugin_communication_hub"):
                    await self._register_plugin_with_hub(manifest.name, plugin)

                logger.success(f"✅ Loaded plugin: {manifest.name}")
                return plugin
            else:
                logger.error(f"❌ Failed to initialize plugin: {manifest.name}")
                return None

        except Exception as e:
            logger.error(f"Failed to load plugin {manifest.name}: {e}")
            return None

    async def _register_plugin_with_hub(self, name: str, plugin: UnifiedPluginBase):
        """Register a plugin with the communication hub."""
        try:
            from meta_learning.orchestration.models.ecosystem_context import (
                PluginInfo,
                PluginStatus,
                CapabilityType,
            )
            import time

            # Map plugin capabilities to CapabilityType enum
            capabilities = []
            for cap in plugin.manifest.capabilities:
                # Try to match capability to CapabilityType, default to UNKNOWN
                try:
                    cap_type = CapabilityType[cap.upper().replace(" ", "_")]
                except KeyError:
                    cap_type = CapabilityType.UNKNOWN
                capabilities.append(cap_type)

            # Create PluginInfo from manifest
            plugin_info = PluginInfo(
                plugin_id=name,
                plugin_name=name,
                status=PluginStatus.ACTIVE,
                version=plugin.manifest.version,
                capabilities=capabilities,
                performance_metrics={"success_rate": 1.0, "response_time_ms": 0.0},
                resource_usage={"cpu_percent": 0.0, "memory_mb": 0.0},
                last_updated=time.time(),
                dependencies=plugin.manifest.dependencies,
                mystical_energy=100.0,
                guild_integration=True,
            )

            # Register with the communication hub
            await self.hub.plugin_communication_hub.register_plugin(plugin_info)
            logger.info(f"🔌 Registered {name} with Plugin Communication Hub")

        except Exception as e:
            logger.warning(f"Failed to register {name} with communication hub: {e}")

    async def start_all_plugins(self):
        """Start all loaded plugins."""
        for name, plugin in self.plugins.items():
            try:
                await plugin.start()
            except Exception as e:
                logger.error(f"Failed to start plugin {name}: {e}")

    async def stop_all_plugins(self):
        """Stop all running plugins."""
        for name, plugin in self.plugins.items():
            try:
                await plugin.stop()
            except Exception as e:
                logger.error(f"Failed to stop plugin {name}: {e}")

    async def create_plugin_from_git(
        self,
        repository_url: str,
        plugin_name: str,
        plugin_type: PluginType,
        capabilities: List[str],
    ) -> Optional[PluginManifest]:
        """Create a new plugin from a Git repository using Mimic/Chimera."""
        try:
            # Use Mimic to analyze and adapt the repository
            if self.hub and hasattr(self.hub, "mimic"):
                mimic_result = await self.hub.mimic.analyze_git_repo(repository_url)

                if mimic_result.get("status") == "success":
                    # Create plugin manifest
                    manifest = PluginManifest(
                        name=plugin_name,
                        version="1.0.0",
                        description=f"Plugin created from {repository_url}",
                        plugin_type=plugin_type,
                        capabilities=capabilities,
                        git_repository=repository_url,
                        intelligence_enabled=True,
                        mesh_integration=True,
                    )

                    # Save manifest
                    await self._save_manifest(manifest)

                    logger.success(
                        f"🎉 Created plugin {plugin_name} from Git repository"
                    )
                    return manifest

        except Exception as e:
            logger.error(f"Failed to create plugin from Git: {e}")

        return None

    async def synthesize_chimera_plugin(
        self, name: str, parent_plugins: List[str], capabilities: List[str]
    ) -> Optional[PluginManifest]:
        """Create a Chimera plugin by combining existing plugins."""
        try:
            # Use Chimera to synthesize plugins
            if self.hub and hasattr(self.hub, "chimera"):
                chimera_result = await self.hub.chimera.synthesize_chimera(
                    name=name, parent_plugin_ids=parent_plugins, mode="sequential"
                )

                if chimera_result.get("status") == "success":
                    # Create plugin manifest
                    manifest = PluginManifest(
                        name=name,
                        version="1.0.0",
                        description=f"Chimera plugin synthesized from {', '.join(parent_plugins)}",
                        plugin_type=PluginType.CHIMERA,
                        capabilities=capabilities,
                        chimera_parents=parent_plugins,
                        intelligence_enabled=True,
                        mesh_integration=True,
                    )

                    # Save manifest
                    await self._save_manifest(manifest)

                    logger.success(f"🧬 Created Chimera plugin {name}")
                    return manifest

        except Exception as e:
            logger.error(f"Failed to synthesize Chimera plugin: {e}")

        return None

    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status."""
        plugin_statuses = {}
        for name, plugin in self.plugins.items():
            plugin_statuses[name] = plugin.get_status()

        return {
            "total_plugins": len(self.plugins),
            "running_plugins": len(
                [p for p in self.plugins.values() if p.status == PluginStatus.RUNNING]
            ),
            "intelligence_enabled_plugins": len(
                [p for p in self.plugins.values() if p.manifest.intelligence_enabled]
            ),
            "git_integrated_plugins": len(
                [p for p in self.plugins.values() if p.manifest.git_repository]
            ),
            "plugins": plugin_statuses,
        }

    # Private methods

    async def _load_manifest(self, manifest_path: Path) -> PluginManifest:
        """Load plugin manifest from file."""
        with open(manifest_path, "r") as f:
            data = json.load(f)

        return PluginManifest(
            name=data["name"],
            version=data["version"],
            description=data["description"],
            plugin_type=PluginType(data["plugin_type"]),
            capabilities=data["capabilities"],
            dependencies=data.get("dependencies", []),
            git_repository=data.get("git_repository"),
            mimic_source=data.get("mimic_source"),
            chimera_parents=data.get("chimera_parents", []),
            author=data.get("author", "AAS"),
            entry_point=data.get("entry_point", "plugin.py"),
            config_schema=data.get("config_schema", {}),
            intelligence_enabled=data.get("intelligence_enabled", True),
            mesh_integration=data.get("mesh_integration", True),
        )

    async def _save_manifest(self, manifest: PluginManifest):
        """Save plugin manifest to file."""
        plugin_dir = self.plugin_directory / manifest.name
        plugin_dir.mkdir(parents=True, exist_ok=True)

        manifest_path = plugin_dir / "manifest.json"

        data = {
            "name": manifest.name,
            "version": manifest.version,
            "description": manifest.description,
            "plugin_type": manifest.plugin_type.value,
            "capabilities": manifest.capabilities,
            "dependencies": manifest.dependencies,
            "git_repository": manifest.git_repository,
            "mimic_source": manifest.mimic_source,
            "chimera_parents": manifest.chimera_parents,
            "author": manifest.author,
            "entry_point": manifest.entry_point,
            "config_schema": manifest.config_schema,
            "intelligence_enabled": manifest.intelligence_enabled,
            "mesh_integration": manifest.mesh_integration,
        }

        with open(manifest_path, "w") as f:
            json.dump(data, f, indent=2)
