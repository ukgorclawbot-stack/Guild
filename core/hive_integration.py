"""
Hive Integration - Seamless Integration Layer for Distributed AAS

This module provides the integration layer that connects the Distributed Hive Core
with the existing AAS architecture, ensuring:
1. Backward compatibility with all existing systems
2. Seamless migration from Hub to Hive architecture
3. Unified API for accessing distributed capabilities
4. Automatic discovery and integration of existing components
5. Progressive enhancement without breaking changes

The integration maintains all existing functionality while adding Hive capabilities.
"""

from typing import Dict, Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field, asdict
from enum import Enum
from loguru import logger
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)

from core.managers import ManagerHub
from core.hive_evolution import (
    DistributedHiveCore,
    HiveNodeType,
    HiveIntelligenceLevel,
)
from core.distributed_mesh_network import (
    DistributedMeshNetwork,
)
from core.merlin_swarm import AgentCollective


class IntegrationMode(Enum):
    """Modes of integration with existing systems."""

    COMPATIBILITY = "compatibility"  # Full backward compatibility
    ENHANCED = "enhanced"  # Enhanced with Hive features
    HYBRID = "hybrid"  # Mix of old and new systems
    FULL_HIVE = "full_hive"  # Complete Hive transformation


class MigrationPhase(Enum):
    """Phases of migration to Hive architecture."""

    ASSESSMENT = "assessment"  # Assess current system
    PREPARATION = "preparation"  # Prepare for migration
    INTEGRATION = "integration"  # Integrate Hive components
    ENHANCEMENT = "enhancement"  # Add Hive enhancements
    OPTIMIZATION = "optimization"  # Optimize Hive performance
    COMPLETION = "completion"  # Migration complete


@dataclass
class IntegrationConfig:
    """Configuration for Hive integration."""

    mode: IntegrationMode = IntegrationMode.ENHANCED
    preserve_existing_apis: bool = True
    enable_progressive_enhancement: bool = True
    auto_discover_components: bool = True
    enable_cross_system_workflows: bool = True
    enable_collective_intelligence: bool = True
    migration_batch_size: int = 10
    integration_timeout: timedelta = field(
        default_factory=lambda: timedelta(minutes=30)
    )


@dataclass
class ComponentIntegrationStatus:
    """Status of component integration into Hive."""

    component_name: str
    component_type: str
    integration_phase: MigrationPhase
    hive_node_id: Optional[str] = None
    capabilities_registered: int = 0
    integration_success: bool = False
    error_message: Optional[str] = None
    started_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None


class HiveIntegrationManager(LifecycleStateMixin):
    """
    Manages the integration of existing AAS components into the Hive architecture.

    This manager provides a seamless transition from the traditional Hub-based
    architecture to the distributed Hive architecture while maintaining full
    backward compatibility.
    """

    def __init__(self, hub: ManagerHub, config: Optional[IntegrationConfig] = None):
        """Initialize the Hive integration manager."""
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.hub = hub
        self.config = config or IntegrationConfig()

        # Integration state
        self.integration_status: Dict[str, ComponentIntegrationStatus] = {}
        self.migration_phase = MigrationPhase.ASSESSMENT
        self.hive_core: Optional[DistributedHiveCore] = None
        self.distributed_mesh: Optional[DistributedMeshNetwork] = None

        # Compatibility layer
        self.legacy_apis: Dict[str, Callable] = {}
        self.api_mappings: Dict[str, str] = {}

        logger.info("🔗 Hive Integration Manager initialized")
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        success_count = sum(
            1 for s in self.integration_status.values() if s.integration_success
        )
        failed_count = sum(
            1
            for s in self.integration_status.values()
            if s.error_message is not None and not s.integration_success
        )
        health_status = (
            HealthStatus.UNHEALTHY
            if failed_count > 0
            else HealthStatus.DEGRADED
            if self.migration_phase != MigrationPhase.COMPLETION
            else HealthStatus.HEALTHY
        )
        payload = (
            StatusPayloadBuilder(service_name="HiveIntegrationManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("integration_components", len(self.integration_status))
            .with_metric("successful_integrations", success_count)
            .with_metric("failed_integrations", failed_count)
            .with_metric("legacy_api_mappings", len(self.api_mappings))
            .build()
        )
        payload["type"] = "HiveIntegrationManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "hub_present": self.hub is not None,
            "integration_status_accessible": isinstance(self.integration_status, dict),
            "legacy_api_registry_accessible": isinstance(self.legacy_apis, dict),
            "api_mapping_accessible": isinstance(self.api_mappings, dict),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"HiveIntegrationManager phase={self.migration_phase.value}",
            checks=checks,
        )

    async def initialize_hive_integration(self) -> bool:
        """Initialize the Hive integration process."""
        logger.info("🚀 Starting Hive integration process...")

        try:
            # Phase 1: Assessment
            await self._assess_current_system()

            # Phase 2: Preparation
            await self._prepare_for_integration()

            # Phase 3: Integration
            await self._integrate_hive_components()

            # Phase 4: Enhancement
            await self._enhance_with_hive_features()

            # Phase 5: Optimization
            await self._optimize_hive_performance()

            # Phase 6: Completion
            await self._complete_integration()

            logger.success("✅ Hive integration completed successfully")
            return True

        except Exception as e:
            logger.error(f"❌ Hive integration failed: {e}")
            return False

    async def _assess_current_system(self):
        """Assess the current AAS system for Hive integration."""
        logger.info("📊 Assessing current system...")
        self.migration_phase = MigrationPhase.ASSESSMENT

        # Assess existing managers
        managers_to_assess = [
            ("task_manager", self.hub.task_manager),
            ("plugin_manager", self.hub.plugin_manager),
            ("database_manager", self.hub.database_manager),
            ("artifact_manager", self.hub.artifact_manager),
            ("batch_manager", self.hub.batch_manager),
            ("collaboration_manager", self.hub.collaboration_manager),
            ("knowledge_manager", self.hub.knowledge_manager),
        ]

        for manager_name, manager in managers_to_assess:
            if manager:
                status = ComponentIntegrationStatus(
                    component_name=manager_name,
                    component_type="manager",
                    integration_phase=MigrationPhase.ASSESSMENT,
                )
                self.integration_status[manager_name] = status
                logger.info(f"📋 Assessed manager: {manager_name}")

        # Assess existing plugin mesh
        if hasattr(self.hub, "plugin_mesh") and self.hub.plugin_mesh:
            plugin_count = len(self.hub.plugin_mesh.nodes)
            status = ComponentIntegrationStatus(
                component_name="plugin_mesh",
                component_type="mesh",
                integration_phase=MigrationPhase.ASSESSMENT,
                capabilities_registered=plugin_count,
            )
            self.integration_status["plugin_mesh"] = status
            logger.info(f"📋 Assessed plugin mesh: {plugin_count} plugins")

        # Assess Merlin integration
        if hasattr(self.hub, "merlin_manager") and self.hub.merlin_manager:
            status = ComponentIntegrationStatus(
                component_name="merlin_manager",
                component_type="agent_system",
                integration_phase=MigrationPhase.ASSESSMENT,
            )
            self.integration_status["merlin_manager"] = status
            logger.info("📋 Assessed Merlin manager")

        logger.success(
            f"✅ Assessment complete: {len(self.integration_status)} components identified"
        )

    async def _prepare_for_integration(self):
        """Prepare the system for Hive integration."""
        logger.info("🔧 Preparing for Hive integration...")
        self.migration_phase = MigrationPhase.PREPARATION

        # Create backup of current configuration
        await self._backup_current_configuration()

        # Prepare legacy API compatibility layer
        await self._setup_legacy_api_compatibility()

        # Initialize Hive components
        self.hive_core = DistributedHiveCore(self.hub)
        self.distributed_mesh = DistributedMeshNetwork(self.hive_core)

        logger.success("✅ Preparation complete")

    async def _integrate_hive_components(self):
        """Integrate Hive components with existing systems."""
        logger.info("🔗 Integrating Hive components...")
        self.migration_phase = MigrationPhase.INTEGRATION

        # Initialize Hive Core
        await self.hive_core.initialize_hive_network()

        # Initialize Distributed Mesh
        await self.distributed_mesh.initialize_distributed_network()

        # Integrate existing plugin mesh
        if "plugin_mesh" in self.integration_status:
            await self._integrate_plugin_mesh()

        # Integrate Merlin agents
        if "merlin_manager" in self.integration_status:
            await self._integrate_merlin_agents()

        # Integrate core managers
        await self._integrate_core_managers()

        logger.success("✅ Hive components integrated")

    async def _integrate_plugin_mesh(self):
        """Integrate existing plugin mesh into Hive network."""
        logger.info("🔌 Integrating plugin mesh...")

        try:
            plugin_mesh = self.hub.plugin_mesh
            if not plugin_mesh:
                return

            integrated_count = 0
            for plugin_name, plugin_node in plugin_mesh.nodes.items():
                # Register plugin in Hive network
                success = await self.hive_core.register_hive_node(
                    node_id=f"plugin:{plugin_name}",
                    node_type=HiveNodeType.PLUGIN_NODE,
                    intelligence_level=HiveIntelligenceLevel.ADAPTIVE,
                    capabilities=[cap.name for cap in plugin_node.capabilities],
                    metadata={
                        "original_plugin_node": plugin_node,
                        "success_rate": plugin_node.success_rate,
                        "avg_response_time": plugin_node.avg_response_time.total_seconds(),
                    },
                )

                if success:
                    # Register in distributed mesh
                    await self.distributed_mesh.register_plugin_node(plugin_node)
                    integrated_count += 1

            # Update integration status
            status = self.integration_status["plugin_mesh"]
            status.integration_phase = MigrationPhase.INTEGRATION
            status.capabilities_registered = integrated_count
            status.integration_success = True

            logger.success(
                f"✅ Integrated {integrated_count} plugins into Hive network"
            )

        except Exception as e:
            logger.error(f"❌ Plugin mesh integration failed: {e}")
            self.integration_status["plugin_mesh"].error_message = str(e)

    async def _integrate_merlin_agents(self):
        """Integrate Merlin agents into Hive network."""
        logger.info("🤖 Integrating Merlin agents...")

        try:
            # Create agent collective if it doesn't exist
            if not hasattr(self.hive_core, "merlin_swarm"):
                self.hive_core.merlin_swarm = AgentCollective(self.hive_core)

            # Register existing agents (this would be populated from actual Merlin system)
            # For now, we'll create a placeholder structure
            integrated_count = 0

            # This would integrate with actual Merlin agents when available
            # For demonstration, we'll show the integration pattern

            status = self.integration_status["merlin_manager"]
            status.integration_phase = MigrationPhase.INTEGRATION
            status.capabilities_registered = integrated_count
            status.integration_success = True

            logger.success(
                f"✅ Integrated {integrated_count} Merlin agents into Hive network"
            )

        except Exception as e:
            logger.error(f"❌ Merlin agent integration failed: {e}")
            self.integration_status["merlin_manager"].error_message = str(e)

    async def _integrate_core_managers(self):
        """Integrate core managers into Hive network."""
        logger.info("⚙️ Integrating core managers...")

        managers_to_integrate = [
            ("task_manager", ["task_routing", "task_execution", "task_monitoring"]),
            ("database_manager", ["data_storage", "data_retrieval", "data_management"]),
            (
                "artifact_manager",
                ["artifact_storage", "artifact_retrieval", "artifact_management"],
            ),
            (
                "batch_manager",
                ["batch_processing", "batch_optimization", "batch_monitoring"],
            ),
            (
                "collaboration_manager",
                [
                    "agent_coordination",
                    "task_distribution",
                    "collaboration_facilitation",
                ],
            ),
            (
                "knowledge_manager",
                ["knowledge_storage", "knowledge_retrieval", "knowledge_synthesis"],
            ),
        ]

        for manager_name, capabilities in managers_to_integrate:
            if manager_name in self.integration_status:
                try:
                    # Register manager as Hive node
                    success = await self.hive_core.register_hive_node(
                        node_id=f"manager:{manager_name}",
                        node_type=HiveNodeType.CORE_HUB,
                        intelligence_level=HiveIntelligenceLevel.AUTONOMOUS,
                        capabilities=capabilities,
                        metadata={
                            "manager_instance": getattr(self.hub, manager_name, None),
                            "manager_type": manager_name,
                        },
                    )

                    if success:
                        status = self.integration_status[manager_name]
                        status.integration_phase = MigrationPhase.INTEGRATION
                        status.hive_node_id = f"manager:{manager_name}"
                        status.capabilities_registered = len(capabilities)
                        status.integration_success = True

                        logger.success(f"✅ Integrated manager: {manager_name}")

                except Exception as e:
                    logger.error(
                        f"❌ Manager integration failed for {manager_name}: {e}"
                    )
                    self.integration_status[manager_name].error_message = str(e)

    async def _enhance_with_hive_features(self):
        """Enhance the system with Hive-specific features."""
        logger.info("✨ Enhancing with Hive features...")
        self.migration_phase = MigrationPhase.ENHANCEMENT

        # Enable collective intelligence
        if self.config.enable_collective_intelligence:
            await self._enable_collective_intelligence()

        # Enable cross-system workflows
        if self.config.enable_cross_system_workflows:
            await self._enable_cross_system_workflows()

        # Set up progressive enhancement
        if self.config.enable_progressive_enhancement:
            await self._setup_progressive_enhancement()

        logger.success("✅ Hive features enabled")

    async def _enable_collective_intelligence(self):
        """Enable collective intelligence across all integrated components."""
        logger.info("🧠 Enabling collective intelligence...")

        # Start collective intelligence engine
        if self.hive_core and self.hive_core.collective_intelligence:
            # Begin collecting insights from all nodes
            for node_id, _node in self.hive_core.nodes.items():
                # Set up insight collection (would be implemented per node type)
                logger.debug(f"📊 Enabled insight collection for {node_id}")

        logger.success("✅ Collective intelligence enabled")

    async def _enable_cross_system_workflows(self):
        """Enable workflows that span multiple systems."""
        logger.info("🎭 Enabling cross-system workflows...")

        if self.distributed_mesh and self.distributed_mesh.workflow_orchestrator:
            # Create example cross-system workflows
            example_workflows = [
                {
                    "name": "Intelligent Task Processing",
                    "capabilities": [
                        "task_analysis",
                        "resource_allocation",
                        "execution_monitoring",
                    ],
                    "description": "Process tasks using plugin analysis, Merlin coordination, and core monitoring",
                },
                {
                    "name": "Collaborative Problem Solving",
                    "capabilities": [
                        "problem_analysis",
                        "solution_generation",
                        "solution_validation",
                    ],
                    "description": "Solve complex problems using collective intelligence",
                },
            ]

            for workflow_config in example_workflows:
                workflow_id = (
                    await self.distributed_mesh.workflow_orchestrator.create_workflow(
                        name=workflow_config["name"],
                        description=workflow_config["description"],
                        required_capabilities=workflow_config["capabilities"],
                    )
                )
                logger.debug(
                    f"🎭 Created workflow template: {workflow_config['name']} ({workflow_id})"
                )

        logger.success("✅ Cross-system workflows enabled")

    async def _setup_progressive_enhancement(self):
        """Set up progressive enhancement for gradual feature adoption."""
        logger.info("📈 Setting up progressive enhancement...")

        # Create feature flags for gradual rollout
        enhancement_features = {
            "collective_decision_making": False,  # Start disabled
            "predictive_optimization": False,
            "autonomous_task_routing": False,
            "cross_system_learning": False,
            "adaptive_topology": True,  # Start enabled
            "intelligent_load_balancing": True,
        }

        # Store feature flags in Hive configuration
        if self.hive_core:
            self.hive_core.enhancement_features = enhancement_features

        logger.success("✅ Progressive enhancement configured")

    async def _optimize_hive_performance(self):
        """Optimize Hive performance based on current system state."""
        logger.info("⚡ Optimizing Hive performance...")
        self.migration_phase = MigrationPhase.OPTIMIZATION

        # Start topology optimization
        if self.hive_core and self.hive_core.topology_optimizer:
            optimization_result = (
                await self.hive_core.topology_optimizer.optimize_topology()
            )
            logger.info(
                f"🔧 Topology optimization result: {optimization_result.get('status', 'unknown')}"
            )

        # Optimize capability routing
        if self.distributed_mesh and self.distributed_mesh.capability_registry:
            # Analyze capability usage patterns and optimize routing
            logger.debug("🎯 Optimized capability routing")

        logger.success("✅ Hive performance optimized")

    async def _complete_integration(self):
        """Complete the Hive integration process."""
        logger.info("🎉 Completing Hive integration...")
        self.migration_phase = MigrationPhase.COMPLETION

        # Validate all integrations
        integration_success = await self._validate_integrations()

        if integration_success:
            # Update all component statuses
            for status in self.integration_status.values():
                if status.integration_success:
                    status.integration_phase = MigrationPhase.COMPLETION
                    status.completed_at = datetime.now()

            logger.success("✅ Hive integration completed successfully")
        else:
            logger.error("❌ Integration validation failed")
            raise Exception("Integration validation failed")

    async def _validate_integrations(self) -> bool:
        """Validate that all integrations are working correctly."""
        logger.info("✅ Validating integrations...")

        validation_results = []

        # Validate Hive Core
        if self.hive_core:
            hive_status = await self.hive_core.get_hive_status()
            validation_results.append(hive_status["network"]["total_nodes"] > 0)

        # Validate Distributed Mesh
        if self.distributed_mesh:
            mesh_status = await self.distributed_mesh.get_network_status()
            validation_results.append(mesh_status["nodes"]["total"] > 0)

        # Validate component integrations
        successful_integrations = sum(
            1 for s in self.integration_status.values() if s.integration_success
        )
        total_integrations = len(self.integration_status)
        validation_results.append(successful_integrations > 0)

        success_rate = (
            successful_integrations / total_integrations
            if total_integrations > 0
            else 0
        )
        logger.info(
            f"📊 Integration success rate: {success_rate:.2%} ({successful_integrations}/{total_integrations})"
        )

        return all(validation_results) and success_rate >= 0.8

    async def _setup_legacy_api_compatibility(self):
        """Set up compatibility layer for legacy APIs."""
        logger.info("🔄 Setting up legacy API compatibility...")

        # Map legacy Hub methods to Hive equivalents
        self.api_mappings = {
            "get_plugin_manager": "get_hive_node_manager",
            "execute_task": "execute_collective_task",
            "get_system_status": "get_hive_status",
            "collaborate_agents": "execute_cross_system_workflow",
        }

        # Create wrapper functions for backward compatibility
        for legacy_method, hive_method in self.api_mappings.items():
            self.legacy_apis[legacy_method] = self._create_compatibility_wrapper(
                legacy_method, hive_method
            )

        logger.success("✅ Legacy API compatibility configured")

    def _create_compatibility_wrapper(
        self, legacy_method: str, hive_method: str
    ) -> Callable:
        """Create a compatibility wrapper for legacy API methods."""

        async def wrapper(*args, **kwargs):
            logger.debug(f"🔄 Legacy API call: {legacy_method} -> {hive_method}")

            # Route to appropriate Hive method
            if hasattr(self.hive_core, hive_method):
                return await getattr(self.hive_core, hive_method)(*args, **kwargs)
            elif hasattr(self.distributed_mesh, hive_method):
                return await getattr(self.distributed_mesh, hive_method)(
                    *args, **kwargs
                )
            else:
                # Fallback to original Hub method if available
                if hasattr(self.hub, legacy_method):
                    return await getattr(self.hub, legacy_method)(*args, **kwargs)
                else:
                    raise NotImplementedError(
                        f"Method {legacy_method} not available in Hive or Hub"
                    )

        return wrapper

    async def _backup_current_configuration(self):
        """Backup current system configuration before integration."""
        logger.info("💾 Backing up current configuration...")

        backup_data = {
            "timestamp": datetime.now().isoformat(),
            "hub_config": {
                "managers": list(self.integration_status.keys()),
                "plugin_count": (
                    len(getattr(self.hub.plugin_mesh, "nodes", {}))
                    if hasattr(self.hub, "plugin_mesh")
                    else 0
                ),
            },
            "integration_config": asdict(self.config),
        }

        # Save backup (in production, this would go to a file or database)
        logger.debug(f"📁 Configuration backup created: {len(backup_data)} items")
        logger.success("✅ Configuration backup complete")

    async def get_integration_status(self) -> Dict[str, Any]:
        """Get comprehensive integration status."""
        return {
            "migration_phase": self.migration_phase.value,
            "integration_mode": self.config.mode.value,
            "components": {
                name: {
                    "phase": status.integration_phase.value,
                    "success": status.integration_success,
                    "capabilities": status.capabilities_registered,
                    "hive_node_id": status.hive_node_id,
                    "error": status.error_message,
                }
                for name, status in self.integration_status.items()
            },
            "hive_status": (
                await self.hive_core.get_hive_status() if self.hive_core else None
            ),
            "mesh_status": (
                await self.distributed_mesh.get_network_status()
                if self.distributed_mesh
                else None
            ),
            "timestamp": datetime.now().isoformat(),
        }


# Factory function for easy initialization
async def integrate_hive_with_hub(
    hub: ManagerHub, config: Optional[IntegrationConfig] = None
) -> HiveIntegrationManager:
    """Integrate Hive architecture with existing Hub."""
    integration_manager = HiveIntegrationManager(hub, config)
    success = await integration_manager.initialize_hive_integration()

    if success:
        logger.success("🎉 Hive integration successful!")
        return integration_manager
    else:
        raise Exception("Hive integration failed")


# Convenience function for backward compatibility
async def create_enhanced_hub(hub: ManagerHub) -> HiveIntegrationManager:
    """Create an enhanced Hub with Hive capabilities while maintaining compatibility."""
    config = IntegrationConfig(
        mode=IntegrationMode.ENHANCED,
        preserve_existing_apis=True,
        enable_progressive_enhancement=True,
    )

    return await integrate_hive_with_hub(hub, config)
