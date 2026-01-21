"""
Plugin Intelligence Mesh

This module creates an intelligent mesh network where plugins can:
1. Discover other plugins and their capabilities automatically
2. Request help from specialized plugins
3. Share data and collaborate on complex tasks
4. Learn from each other's successes and failures
5. Form dynamic collaboration chains for multi-step workflows

The mesh transforms isolated plugins into a collaborative intelligence network.
"""

from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from loguru import logger
import asyncio
import json
import uuid
from pathlib import Path


class CollaborationType(Enum):
    """Types of plugin collaboration."""
    REQUEST_RESPONSE = "request_response"
    DATA_SHARING = "data_sharing"
    TASK_DELEGATION = "task_delegation"
    CAPABILITY_REQUEST = "capability_request"
    KNOWLEDGE_EXCHANGE = "knowledge_exchange"
    WORKFLOW_CHAIN = "workflow_chain"


class PluginState(Enum):
    """Plugin states in the mesh."""
    DISCOVERING = "discovering"
    AVAILABLE = "available"
    BUSY = "busy"
    COLLABORATING = "collaborating"
    OFFLINE = "offline"


@dataclass
class PluginCapability:
    """Represents a capability that a plugin can provide."""
    name: str
    description: str
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    complexity_level: float  # 0.0-1.0
    estimated_duration: Optional[timedelta] = None
    dependencies: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)


@dataclass
class CollaborationRequest:
    """Represents a request for collaboration between plugins."""
    id: str
    requesting_plugin: str
    target_plugin: Optional[str]  # None for broadcast
    collaboration_type: CollaborationType
    capability_needed: str
    context: Dict[str, Any]
    priority: float  # 0.0-1.0
    deadline: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    status: str = "pending"


@dataclass
class PluginNode:
    """Represents a plugin in the intelligence mesh."""
    name: str
    instance: Any
    capabilities: List[PluginCapability] = field(default_factory=list)
    state: PluginState = PluginState.DISCOVERING
    current_collaborations: Set[str] = field(default_factory=set)
    success_rate: float = 0.8  # Historical success rate
    avg_response_time: timedelta = field(default_factory=lambda: timedelta(seconds=5))
    specialization_score: Dict[str, float] = field(default_factory=dict)
    last_heartbeat: datetime = field(default_factory=datetime.now)
    
    # Collaboration callbacks
    on_capability_request: Optional[Callable] = None
    on_collaboration_offer: Optional[Callable] = None
    on_data_received: Optional[Callable] = None


class PluginIntelligenceMesh:
    """
    The central intelligence mesh that coordinates plugin collaboration.
    
    This creates a self-organizing network where plugins can discover each other,
    share capabilities, and collaborate on complex tasks automatically.
    """

    def __init__(self, hub=None):
        """Initialize the plugin intelligence mesh."""
        self.hub = hub
        self.nodes: Dict[str, PluginNode] = {}
        self.collaboration_requests: Dict[str, CollaborationRequest] = {}
        self.collaboration_history: List[Dict[str, Any]] = []
        self.capability_index: Dict[str, List[str]] = {}  # capability -> plugin names
        self.workflow_chains: Dict[str, List[str]] = {}  # workflow_id -> plugin chain
        
        # Mesh intelligence
        self._learning_enabled = True
        self._auto_discovery_enabled = True
        self._collaboration_timeout = timedelta(minutes=10)
        
        logger.info("🕸️ Plugin Intelligence Mesh initialized")

    def register_plugin(
        self, 
        plugin_name: str, 
        plugin_instance: Any,
        capabilities: Optional[List[PluginCapability]] = None
    ) -> bool:
        """
        Register a plugin in the intelligence mesh.
        
        Args:
            plugin_name: Unique plugin identifier
            plugin_instance: The plugin instance
            capabilities: List of capabilities the plugin provides
            
        Returns:
            True if registration successful
        """
        try:
            # Auto-discover capabilities if not provided
            if capabilities is None:
                capabilities = self._auto_discover_capabilities(plugin_instance)
            
            # Create plugin node
            node = PluginNode(
                name=plugin_name,
                instance=plugin_instance,
                capabilities=capabilities,
                state=PluginState.AVAILABLE
            )
            
            # Set up collaboration callbacks if plugin supports them
            self._setup_collaboration_callbacks(node)
            
            # Register in mesh
            self.nodes[plugin_name] = node
            
            # Update capability index
            for capability in capabilities:
                if capability.name not in self.capability_index:
                    self.capability_index[capability.name] = []
                self.capability_index[capability.name].append(plugin_name)
            
            # Announce to other plugins
            self._announce_plugin_availability(plugin_name, capabilities)
            
            logger.success(f"🔌 Plugin {plugin_name} registered in mesh with {len(capabilities)} capabilities")
            return True
            
        except Exception as e:
            logger.error(f"Failed to register plugin {plugin_name}: {e}")
            return False

    def discover_plugins_for_capability(self, capability_name: str) -> List[PluginNode]:
        """
        Discover plugins that can provide a specific capability.
        
        Args:
            capability_name: The capability to search for
            
        Returns:
            List of plugin nodes that can provide the capability
        """
        plugin_names = self.capability_index.get(capability_name, [])
        available_plugins = []
        
        for plugin_name in plugin_names:
            node = self.nodes.get(plugin_name)
            if node and node.state in [PluginState.AVAILABLE, PluginState.COLLABORATING]:
                available_plugins.append(node)
        
        # Sort by specialization score and success rate
        available_plugins.sort(
            key=lambda p: (
                p.specialization_score.get(capability_name, 0.5),
                p.success_rate,
                -p.avg_response_time.total_seconds()
            ),
            reverse=True
        )
        
        return available_plugins

    def request_collaboration(
        self,
        requesting_plugin: str,
        capability_needed: str,
        context: Dict[str, Any],
        target_plugin: Optional[str] = None,
        priority: float = 0.5,
        deadline: Optional[datetime] = None
    ) -> str:
        """
        Request collaboration from other plugins.
        
        Args:
            requesting_plugin: Name of the plugin making the request
            capability_needed: The capability being requested
            context: Context data for the collaboration
            target_plugin: Specific plugin to request from (None for auto-selection)
            priority: Request priority (0.0-1.0)
            deadline: Optional deadline for the collaboration
            
        Returns:
            Collaboration request ID
        """
        request_id = f"collab-{uuid.uuid4().hex[:12]}"
        
        # Create collaboration request
        request = CollaborationRequest(
            id=request_id,
            requesting_plugin=requesting_plugin,
            target_plugin=target_plugin,
            collaboration_type=CollaborationType.CAPABILITY_REQUEST,
            capability_needed=capability_needed,
            context=context,
            priority=priority,
            deadline=deadline
        )
        
        self.collaboration_requests[request_id] = request
        
        # Find suitable plugins if no target specified
        if target_plugin is None:
            suitable_plugins = self.discover_plugins_for_capability(capability_needed)
            if suitable_plugins:
                target_plugin = suitable_plugins[0].name
                request.target_plugin = target_plugin
        
        if target_plugin:
            # Send collaboration request
            success = self._send_collaboration_request(request)
            if success:
                logger.info(f"🤝 Collaboration requested: {requesting_plugin} → {target_plugin} for {capability_needed}")
            else:
                request.status = "failed"
                logger.warning(f"Failed to send collaboration request to {target_plugin}")
        else:
            request.status = "no_providers"
            logger.warning(f"No plugins available for capability: {capability_needed}")
        
        return request_id

    def create_workflow_chain(
        self,
        workflow_id: str,
        capabilities_sequence: List[str],
        context: Dict[str, Any]
    ) -> bool:
        """
        Create a workflow chain where multiple plugins collaborate in sequence.
        
        Args:
            workflow_id: Unique workflow identifier
            capabilities_sequence: Ordered list of capabilities needed
            context: Shared context for the workflow
            
        Returns:
            True if workflow chain created successfully
        """
        try:
            plugin_chain = []
            
            # Find best plugin for each capability
            for capability in capabilities_sequence:
                suitable_plugins = self.discover_plugins_for_capability(capability)
                if not suitable_plugins:
                    logger.error(f"No plugins available for capability: {capability}")
                    return False
                
                # Select best plugin (not already in chain to avoid conflicts)
                selected_plugin = None
                for plugin in suitable_plugins:
                    if plugin.name not in plugin_chain:
                        selected_plugin = plugin.name
                        break
                
                if not selected_plugin:
                    # If all suitable plugins are in chain, use the best one anyway
                    selected_plugin = suitable_plugins[0].name
                
                plugin_chain.append(selected_plugin)
            
            # Store workflow chain
            self.workflow_chains[workflow_id] = plugin_chain
            
            # Notify plugins about the workflow
            for i, plugin_name in enumerate(plugin_chain):
                node = self.nodes.get(plugin_name)
                if node and hasattr(node.instance, 'on_workflow_assigned'):
                    try:
                        node.instance.on_workflow_assigned(
                            workflow_id=workflow_id,
                            position=i,
                            total_steps=len(plugin_chain),
                            context=context
                        )
                    except Exception as e:
                        logger.debug(f"Plugin {plugin_name} doesn't support workflow notifications: {e}")
            
            logger.success(f"🔗 Workflow chain created: {workflow_id} → {' → '.join(plugin_chain)}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create workflow chain {workflow_id}: {e}")
            return False

    def execute_workflow_chain(
        self,
        workflow_id: str,
        initial_data: Any,
        context: Optional[Dict[str, Any]] = None
    ) -> Any:
        """
        Execute a workflow chain, passing data through each plugin in sequence.
        
        Args:
            workflow_id: The workflow to execute
            initial_data: Initial data to pass to first plugin
            context: Optional context data
            
        Returns:
            Final result from the workflow chain
        """
        if workflow_id not in self.workflow_chains:
            logger.error(f"Workflow chain not found: {workflow_id}")
            return None
        
        plugin_chain = self.workflow_chains[workflow_id]
        current_data = initial_data
        context = context or {}
        
        logger.info(f"🚀 Executing workflow chain: {workflow_id}")
        
        for i, plugin_name in enumerate(plugin_chain):
            node = self.nodes.get(plugin_name)
            if not node:
                logger.error(f"Plugin not found in workflow: {plugin_name}")
                return None
            
            try:
                # Update plugin state
                node.state = PluginState.COLLABORATING
                
                # Execute plugin capability
                if hasattr(node.instance, 'execute_capability'):
                    current_data = node.instance.execute_capability(
                        data=current_data,
                        context=context,
                        workflow_id=workflow_id,
                        step=i
                    )
                else:
                    logger.warning(f"Plugin {plugin_name} doesn't support workflow execution")
                
                # Update state back to available
                node.state = PluginState.AVAILABLE
                
                logger.debug(f"✅ Workflow step {i+1}/{len(plugin_chain)} completed by {plugin_name}")
                
            except Exception as e:
                logger.error(f"Workflow step failed at {plugin_name}: {e}")
                node.state = PluginState.AVAILABLE
                return None
        
        logger.success(f"🎉 Workflow chain completed: {workflow_id}")
        return current_data

    def get_mesh_intelligence_report(self) -> Dict[str, Any]:
        """
        Generate an intelligence report about the current mesh state.
        
        Returns:
            Comprehensive report about mesh health and capabilities
        """
        total_plugins = len(self.nodes)
        available_plugins = sum(1 for n in self.nodes.values() if n.state == PluginState.AVAILABLE)
        total_capabilities = sum(len(n.capabilities) for n in self.nodes.values())
        active_collaborations = len([r for r in self.collaboration_requests.values() if r.status == "active"])
        
        # Capability distribution
        capability_distribution = {}
        for capability, plugins in self.capability_index.items():
            capability_distribution[capability] = len(plugins)
        
        # Top performing plugins
        top_performers = sorted(
            self.nodes.values(),
            key=lambda n: n.success_rate,
            reverse=True
        )[:5]
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "mesh_health": {
                "total_plugins": total_plugins,
                "available_plugins": available_plugins,
                "availability_rate": available_plugins / total_plugins if total_plugins > 0 else 0,
                "total_capabilities": total_capabilities,
                "active_collaborations": active_collaborations
            },
            "capability_distribution": capability_distribution,
            "top_performers": [
                {
                    "name": p.name,
                    "success_rate": p.success_rate,
                    "capabilities": len(p.capabilities),
                    "avg_response_time": p.avg_response_time.total_seconds()
                }
                for p in top_performers
            ],
            "recent_collaborations": len(self.collaboration_history[-10:]),
            "workflow_chains": len(self.workflow_chains)
        }
        
        return report

    def _auto_discover_capabilities(self, plugin_instance: Any) -> List[PluginCapability]:
        """Auto-discover capabilities from a plugin instance."""
        capabilities = []
        
        # Check for standard capability methods
        standard_capabilities = [
            "process_data", "analyze", "transform", "validate", "generate",
            "search", "filter", "aggregate", "classify", "predict"
        ]
        
        for cap_name in standard_capabilities:
            if hasattr(plugin_instance, cap_name):
                capability = PluginCapability(
                    name=cap_name,
                    description=f"Auto-discovered {cap_name} capability",
                    input_schema={"type": "any"},
                    output_schema={"type": "any"},
                    complexity_level=0.5,
                    tags=["auto_discovered"]
                )
                capabilities.append(capability)
        
        # Check for manifest-defined capabilities
        if hasattr(plugin_instance, 'get_capabilities'):
            try:
                manifest_caps = plugin_instance.get_capabilities()
                if isinstance(manifest_caps, list):
                    capabilities.extend(manifest_caps)
            except Exception as e:
                logger.debug(f"Failed to get manifest capabilities: {e}")
        
        return capabilities

    def _setup_collaboration_callbacks(self, node: PluginNode):
        """Set up collaboration callbacks for a plugin node."""
        instance = node.instance
        
        # Set up capability request callback
        if hasattr(instance, 'handle_capability_request'):
            node.on_capability_request = instance.handle_capability_request
        
        # Set up collaboration offer callback
        if hasattr(instance, 'handle_collaboration_offer'):
            node.on_collaboration_offer = instance.handle_collaboration_offer
        
        # Set up data received callback
        if hasattr(instance, 'handle_data_received'):
            node.on_data_received = instance.handle_data_received

    def _announce_plugin_availability(self, plugin_name: str, capabilities: List[PluginCapability]):
        """Announce a new plugin's availability to other plugins in the mesh."""
        announcement = {
            "event": "plugin_joined",
            "plugin": plugin_name,
            "capabilities": [cap.name for cap in capabilities],
            "timestamp": datetime.now().isoformat()
        }
        
        # Notify all other plugins
        for other_name, other_node in self.nodes.items():
            if other_name != plugin_name and hasattr(other_node.instance, 'on_mesh_event'):
                try:
                    other_node.instance.on_mesh_event(announcement)
                except Exception as e:
                    logger.debug(f"Plugin {other_name} doesn't handle mesh events: {e}")

    def _send_collaboration_request(self, request: CollaborationRequest) -> bool:
        """Send a collaboration request to the target plugin."""
        target_node = self.nodes.get(request.target_plugin)
        if not target_node:
            return False
        
        if target_node.on_capability_request:
            try:
                response = target_node.on_capability_request(
                    request_id=request.id,
                    requesting_plugin=request.requesting_plugin,
                    capability=request.capability_needed,
                    context=request.context
                )
                
                if response:
                    request.status = "accepted"
                    target_node.current_collaborations.add(request.id)
                    return True
                else:
                    request.status = "declined"
                    return False
                    
            except Exception as e:
                logger.error(f"Error sending collaboration request: {e}")
                request.status = "error"
                return False
        
        return False

    def learn_from_collaboration(
        self,
        collaboration_id: str,
        success: bool,
        duration: timedelta,
        quality_score: float = 0.8
    ):
        """
        Learn from collaboration outcomes to improve future matching.
        
        Args:
            collaboration_id: The collaboration that completed
            success: Whether the collaboration was successful
            duration: How long the collaboration took
            quality_score: Quality score of the result (0.0-1.0)
        """
        if not self._learning_enabled:
            return
        
        request = self.collaboration_requests.get(collaboration_id)
        if not request:
            return
        
        # Update plugin performance metrics
        target_plugin = request.target_plugin
        if target_plugin and target_plugin in self.nodes:
            node = self.nodes[target_plugin]
            
            # Update success rate (exponential moving average)
            alpha = 0.1  # Learning rate
            if success:
                node.success_rate = (1 - alpha) * node.success_rate + alpha * 1.0
            else:
                node.success_rate = (1 - alpha) * node.success_rate + alpha * 0.0
            
            # Update average response time
            node.avg_response_time = (
                timedelta(seconds=(1 - alpha) * node.avg_response_time.total_seconds() + alpha * duration.total_seconds())
            )
            
            # Update specialization score for this capability
            capability = request.capability_needed
            current_score = node.specialization_score.get(capability, 0.5)
            if success:
                new_score = min(1.0, current_score + alpha * quality_score)
            else:
                new_score = max(0.0, current_score - alpha * 0.2)
            node.specialization_score[capability] = new_score
        
        # Record collaboration history
        self.collaboration_history.append({
            "collaboration_id": collaboration_id,
            "requesting_plugin": request.requesting_plugin,
            "target_plugin": target_plugin,
            "capability": request.capability_needed,
            "success": success,
            "duration_seconds": duration.total_seconds(),
            "quality_score": quality_score,
            "timestamp": datetime.now().isoformat()
        })
        
        # Clean up old history (keep last 1000 entries)
        if len(self.collaboration_history) > 1000:
            self.collaboration_history = self.collaboration_history[-1000:]
        
        logger.info(f"📊 Learned from collaboration {collaboration_id}: success={success}, quality={quality_score}")

    def get_plugin_recommendations(self, capability: str, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Get intelligent recommendations for plugins that can handle a capability.
        
        Args:
            capability: The capability needed
            context: Context about the task
            
        Returns:
            List of plugin recommendations with scores and reasoning
        """
        suitable_plugins = self.discover_plugins_for_capability(capability)
        recommendations = []
        
        for plugin in suitable_plugins:
            # Calculate recommendation score
            base_score = plugin.success_rate * 0.4
            specialization_score = plugin.specialization_score.get(capability, 0.5) * 0.4
            availability_score = (1.0 if plugin.state == PluginState.AVAILABLE else 0.5) * 0.2
            
            total_score = base_score + specialization_score + availability_score
            
            # Generate reasoning
            reasoning = []
            if plugin.success_rate > 0.8:
                reasoning.append("High success rate")
            if plugin.specialization_score.get(capability, 0) > 0.7:
                reasoning.append(f"Specialized in {capability}")
            if plugin.state == PluginState.AVAILABLE:
                reasoning.append("Currently available")
            if len(plugin.current_collaborations) == 0:
                reasoning.append("Not currently busy")
            
            recommendations.append({
                "plugin_name": plugin.name,
                "score": total_score,
                "reasoning": reasoning,
                "success_rate": plugin.success_rate,
                "avg_response_time": plugin.avg_response_time.total_seconds(),
                "current_state": plugin.state.value,
                "specialization": plugin.specialization_score.get(capability, 0.5)
            })
        
        # Sort by score
        recommendations.sort(key=lambda r: r["score"], reverse=True)
        
        return recommendations