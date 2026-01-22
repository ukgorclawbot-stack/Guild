"""AAS integration orchestrator for meta-learning capabilities."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent
from typing import TYPE_CHECKING
from ..synthesis.strategy_synthesizer import StrategySynthesizer
from ..discovery.capability_discovery_engine import CapabilityDiscoveryEngine
from .plugin_connector import PluginConnector
from .insight_translator import InsightTranslator
from .protocol_compatibility_manager import ProtocolCompatibilityManager
from .bidirectional_communication_hub import BidirectionalCommunicationHub

if TYPE_CHECKING:
    from ..core.engine import MetaLearningEngine


class IntegrationStatus(Enum):
    """Status of AAS integration."""

    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    OPTIMIZING = "optimizing"
    ERROR = "error"


class ComponentType(Enum):
    """Types of AAS components."""

    PLUGIN = "plugin"
    SERVICE = "service"
    UTILITY = "utility"
    MONITOR = "monitor"
    AUTOMATION = "automation"


@dataclass
class AASComponent:
    """Represents an AAS ecosystem component."""

    component_id: str
    component_name: str
    component_type: ComponentType
    version: str
    capabilities: List[str]
    integration_status: IntegrationStatus
    meta_learning_enabled: bool = False
    optimization_history: List[Dict[str, Any]] = field(default_factory=list)
    performance_metrics: Dict[str, float] = field(default_factory=dict)
    last_interaction: Optional[datetime] = None


@dataclass
class IntegrationInsight:
    """Represents a meta-learning insight for AAS components."""

    insight_id: str
    source_component: str
    target_components: List[str]
    insight_type: str
    insight_data: Dict[str, Any]
    confidence_score: float
    implementation_priority: str
    expected_benefit: float
    created_timestamp: datetime


@dataclass
class EcosystemState:
    """Complete state of the AAS ecosystem integration."""

    total_components: int
    connected_components: int
    optimized_components: int
    active_insights: int
    integration_health_score: float
    ecosystem_performance_improvement: float
    last_ecosystem_scan: Optional[datetime] = None


class AASIntegrationOrchestrator(BaseComponent):
    """Coordinates integration between meta-learning and AAS ecosystem."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("aas_integration_orchestrator", config)

        self.auto_discovery_enabled = self.config.get("auto_discovery_enabled", True)
        self.optimization_interval = self.config.get("optimization_interval", 1800)
        self.insight_sharing_enabled = self.config.get("insight_sharing_enabled", True)
        self.compatibility_mode = self.config.get("compatibility_mode", "full")
        self.performance_monitoring_enabled = self.config.get(
            "performance_monitoring", True
        )

        self.plugin_connector = PluginConnector(self.config.get("plugin_connector", {}))
        self.insight_translator = InsightTranslator(
            self.config.get("insight_translator", {})
        )
        self.compatibility_manager = ProtocolCompatibilityManager(
            self.config.get("compatibility_manager", {})
        )
        self.communication_hub = BidirectionalCommunicationHub(
            self.config.get("communication_hub", {})
        )

        self.meta_learning_engine: Optional["MetaLearningEngine"] = None
        self.strategy_synthesizer: Optional[StrategySynthesizer] = None
        self.capability_discovery_engine: Optional[CapabilityDiscoveryEngine] = None

        self.connected_components: Dict[str, AASComponent] = {}
        self.component_registry: Dict[str, Dict[str, Any]] = {}
        self.integration_insights: deque = deque(maxlen=1000)

        self.ecosystem_state = EcosystemState(
            total_components=0,
            connected_components=0,
            optimized_components=0,
            active_insights=0,
            integration_health_score=1.0,
            ecosystem_performance_improvement=0.0,
        )

        self.component_performance_history: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=100)
        )
        self.optimization_results: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.ecosystem_optimization_cycles: List[Dict[str, Any]] = []

        self.integration_metrics = {
            "components_discovered": 0,
            "successful_integrations": 0,
            "optimization_cycles_completed": 0,
            "insights_generated": 0,
            "insights_implemented": 0,
            "average_performance_improvement": 0.0,
            "ecosystem_intelligence_enhancement": 0.0,
            "integration_stability_score": 1.0,
        }

    def initialize(self) -> None:
        """Initialize the AAS Integration Orchestrator."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for AASIntegrationOrchestrator")

        self.plugin_connector.initialize()
        self.insight_translator.initialize()
        self.compatibility_manager.initialize()
        self.communication_hub.initialize()

        if self.auto_discovery_enabled:
            self._discover_aas_ecosystem_sync()
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate orchestrator configuration."""
        if self.optimization_interval <= 0:
            self.logger.error("optimization_interval must be > 0")
            return False
        return True

    async def connect_to_aas_ecosystem(self) -> Dict[str, Any]:
        """Connect to the entire AAS ecosystem and establish integration."""
        discovery_result = await self._discover_aas_ecosystem()
        connection_results = []
        for component_info in discovery_result["discovered_components"]:
            connection_results.append(await self._connect_to_component(component_info))

        await self._setup_bidirectional_communication(connection_results)
        await self._validate_ecosystem_compatibility(connection_results)
        await self._initialize_insight_sharing(connection_results)
        await self._perform_initial_ecosystem_optimization(connection_results)
        await self._update_ecosystem_state(connection_results)

        successful_connections = len(
            [r for r in connection_results if r.get("connected")]
        )
        report = {
            "connection_timestamp": datetime.now().isoformat(),
            "discovery_result": discovery_result,
            "connection_results": connection_results,
            "successful_connections": successful_connections,
            "total_components_discovered": len(
                discovery_result["discovered_components"]
            ),
            "integration_success_rate": (
                successful_connections / len(discovery_result["discovered_components"])
                if discovery_result["discovered_components"]
                else 0.0
            ),
        }
        self.integration_metrics["components_discovered"] += len(
            discovery_result["discovered_components"]
        )
        self.integration_metrics["successful_integrations"] += successful_connections
        return report

    async def optimize_aas_component(self, component_id: str) -> Dict[str, Any]:
        """Optimize a specific AAS component using meta-learning insights."""
        if component_id not in self.connected_components:
            return {
                "component_id": component_id,
                "optimization_status": "blocked",
                "reason": "Component not connected",
            }

        component = self.connected_components[component_id]
        component_analysis = await self._analyze_component_performance(component)
        meta_insights = await self._generate_component_insights(
            component, component_analysis
        )
        translated_insights = (
            await self.insight_translator.translate_insights_for_component(
                meta_insights, component
            )
        )
        optimization_validation = await self._validate_component_optimization(
            component, translated_insights
        )
        if not optimization_validation.get("safe_to_proceed", True):
            return {
                "component_id": component_id,
                "optimization_status": "blocked",
                "reason": optimization_validation.get("reason", "validation_failed"),
            }
        optimization_application = await self._apply_component_optimizations(
            component, translated_insights
        )
        effectiveness_measurement = await self._measure_optimization_effectiveness(
            component, component_analysis, optimization_application
        )
        await self._update_component_post_optimization(
            component, optimization_application, effectiveness_measurement
        )

        report = {
            "component_id": component_id,
            "optimization_timestamp": datetime.now().isoformat(),
            "optimization_status": "completed",
            "component_analysis": component_analysis,
            "meta_insights_generated": len(meta_insights),
            "translated_insights": len(translated_insights),
            "optimization_validation": optimization_validation,
            "optimization_application": optimization_application,
            "effectiveness_measurement": effectiveness_measurement,
            "performance_improvement": effectiveness_measurement.get(
                "performance_improvement", 0.0
            ),
            "optimization_success": effectiveness_measurement.get(
                "optimization_successful", False
            ),
        }
        self.optimization_results[component_id].append(report)
        return report

    async def share_ecosystem_insights(self) -> Dict[str, Any]:
        """Share insights across the ecosystem."""
        if not self.insight_sharing_enabled:
            return {"status": "disabled"}

        insights = [insight for insight in self.integration_insights]
        payload = {
            "insights": [self._serialize_insight(insight) for insight in insights],
            "timestamp": datetime.now().isoformat(),
        }
        broadcast_result = await self.communication_hub.broadcast(payload)
        return {"broadcast": broadcast_result, "insights_shared": len(insights)}

    async def get_integration_status(self) -> Dict[str, Any]:
        """Get integration status."""
        return {
            "ecosystem_state": {
                "total_components": self.ecosystem_state.total_components,
                "connected_components": self.ecosystem_state.connected_components,
                "optimized_components": self.ecosystem_state.optimized_components,
                "integration_health_score": self.ecosystem_state.integration_health_score,
            },
            "integration_metrics": self.integration_metrics,
            "communication_hub": self.communication_hub.get_status(),
        }

    async def _comprehensive_ecosystem_discovery(self) -> Dict[str, Any]:
        discovered = await self.plugin_connector.discover_plugins()
        return {
            "discovered_components": discovered,
            "timestamp": datetime.now().isoformat(),
        }

    async def _discover_aas_ecosystem(self) -> Dict[str, Any]:
        """Discover AAS ecosystem components."""
        return await self._comprehensive_ecosystem_discovery()

    async def _connect_to_component(
        self, component_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        connection = await self.plugin_connector.connect_plugin(component_info)
        component_id = connection["plugin_id"]
        component_type = component_info.get(
            "component_type", ComponentType.PLUGIN.value
        )
        try:
            component_type_enum = ComponentType(component_type)
        except ValueError:
            component_type_enum = ComponentType.PLUGIN
        component = AASComponent(
            component_id=component_id,
            component_name=component_info.get("name", component_id),
            component_type=component_type_enum,
            version=component_info.get("version", "1.0"),
            capabilities=list(component_info.get("capabilities", [])),
            integration_status=IntegrationStatus.CONNECTED,
        )
        self.connected_components[component_id] = component
        return {
            "component_id": component_id,
            "connected": True,
            "capabilities": component.capabilities,
        }

    async def _generate_component_insights(
        self, component: AASComponent, analysis: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        insight = IntegrationInsight(
            insight_id=f"insight_{component.component_id}_{len(self.integration_insights) + 1}",
            source_component=component.component_id,
            target_components=[component.component_id],
            insight_type="performance",
            insight_data={
                "suggested_improvement": analysis.get("weak_spot", "general")
            },
            confidence_score=0.7,
            implementation_priority="medium",
            expected_benefit=0.1,
            created_timestamp=datetime.now(),
        )
        self.integration_insights.append(insight)
        return [self._serialize_insight(insight)]

    async def _analyze_component_performance(
        self, component: AASComponent
    ) -> Dict[str, Any]:
        metrics = component.performance_metrics or {"throughput": 0.5}
        numeric_metrics = {
            key: float(value)
            for key, value in metrics.items()
            if isinstance(value, (int, float))
        }
        weakest = "general"
        if numeric_metrics:
            lowest_metric = None
            lowest_value = None
            for key, value in numeric_metrics.items():
                if lowest_value is None or value < lowest_value:
                    lowest_metric = key
                    lowest_value = value
            if lowest_metric is not None:
                weakest = lowest_metric
        return {"metrics": metrics, "weak_spot": weakest}

    async def _validate_component_optimization(
        self, component: AASComponent, insights: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        compatibility = await self.compatibility_manager.validate_component_protocol(
            {
                "component_id": component.component_id,
                "protocol_version": component.version,
            }
        )
        return {
            "safe_to_proceed": compatibility.compatible,
            "reason": "incompatible_protocol" if not compatibility.compatible else "ok",
        }

    async def _apply_component_optimizations(
        self, component: AASComponent, insights: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        await self.communication_hub.send_to_component(
            component.component_id, {"insights": insights}
        )
        return {"applied": True, "insights": len(insights)}

    async def _measure_optimization_effectiveness(
        self,
        component: AASComponent,
        analysis: Dict[str, Any],
        application: Dict[str, Any],
    ) -> Dict[str, Any]:
        improvement = 0.05 if application.get("applied") else 0.0
        return {
            "performance_improvement": improvement,
            "optimization_successful": improvement > 0.0,
        }

    async def _update_component_post_optimization(
        self,
        component: AASComponent,
        application: Dict[str, Any],
        effectiveness: Dict[str, Any],
    ) -> None:
        component.last_interaction = datetime.now()
        component.optimization_history.append(
            {
                "timestamp": datetime.now().isoformat(),
                "effectiveness": effectiveness,
            }
        )

    async def _setup_bidirectional_communication(
        self, connection_results: List[Dict[str, Any]]
    ) -> None:
        for connection in connection_results:
            if connection.get("connected"):
                await self.communication_hub.register_component(
                    connection["component_id"], connection
                )

    async def _validate_ecosystem_compatibility(
        self, connection_results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        results = []
        for connection in connection_results:
            report = await self.compatibility_manager.validate_component_protocol(
                {
                    "component_id": connection["component_id"],
                    "protocol_version": "1.0",
                }
            )
            results.append(report)
        return {
            "compatible_components": len([r for r in results if r.compatible]),
            "total_components": len(results),
        }

    async def _initialize_insight_sharing(
        self, connection_results: List[Dict[str, Any]]
    ) -> None:
        if not self.insight_sharing_enabled:
            return
        await self.communication_hub.broadcast(
            {"message": "insight_sharing_initialized"}
        )

    async def _perform_initial_ecosystem_optimization(
        self, connection_results: List[Dict[str, Any]]
    ) -> None:
        for connection in connection_results:
            if connection.get("connected"):
                await self.optimize_aas_component(connection["component_id"])

    async def _update_ecosystem_state(
        self, connection_results: List[Dict[str, Any]]
    ) -> None:
        total = len(connection_results)
        connected = len([r for r in connection_results if r.get("connected")])
        self.ecosystem_state.total_components = total
        self.ecosystem_state.connected_components = connected
        self.ecosystem_state.active_insights = len(self.integration_insights)
        self.ecosystem_state.last_ecosystem_scan = datetime.now()

    def _discover_aas_ecosystem_sync(self) -> None:
        self.ecosystem_state.last_ecosystem_scan = datetime.now()

    def _serialize_insight(self, insight: IntegrationInsight) -> Dict[str, Any]:
        return {
            "insight_id": insight.insight_id,
            "source_component": insight.source_component,
            "target_components": insight.target_components,
            "insight_type": insight.insight_type,
            "insight_data": insight.insight_data,
            "confidence_score": insight.confidence_score,
            "implementation_priority": insight.implementation_priority,
            "expected_benefit": insight.expected_benefit,
            "created_timestamp": insight.created_timestamp.isoformat(),
        }
