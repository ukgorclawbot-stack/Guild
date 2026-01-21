"""
Intelligent Plugin Base Class

This base class provides plugins with automatic intelligence mesh integration,
allowing them to discover and collaborate with other plugins seamlessly.

Plugins that inherit from this class automatically get:
- Mesh registration and capability discovery
- Collaboration request handling
- Workflow chain participation
- Learning from collaboration outcomes
- Smart plugin discovery and delegation
"""

from typing import Dict, List, Optional, Any, Callable
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from loguru import logger
import asyncio

from core.plugin_intelligence_mesh import PluginCapability, CollaborationType


@dataclass
class PluginContext:
    """Context information available to intelligent plugins."""
    plugin_name: str
    mesh_available: bool
    hub_available: bool
    collaboration_enabled: bool
    current_collaborations: List[str]
    available_capabilities: List[str]


class IntelligentPluginBase(ABC):
    """
    Base class for intelligent plugins that can participate in the mesh.
    
    Plugins inheriting from this class automatically get mesh integration
    and collaboration capabilities.
    """

    def __init__(self, name: str, hub=None):
        """Initialize the intelligent plugin."""
        self.name = name
        self.hub = hub
        self._mesh = None
        self._context = PluginContext(
            plugin_name=name,
            mesh_available=False,
            hub_available=hub is not None,
            collaboration_enabled=False,
            current_collaborations=[],
            available_capabilities=[]
        )
        
        # Collaboration state
        self._active_collaborations: Dict[str, Dict[str, Any]] = {}
        self._collaboration_handlers: Dict[str, Callable] = {}
        
        # Performance tracking
        self._success_count = 0
        self._failure_count = 0
        self._total_response_time = timedelta()
        
        logger.debug(f"🔌 Intelligent plugin {name} initialized")

    def initialize_mesh_integration(self):
        """Initialize mesh integration if hub is available."""
        if self.hub and hasattr(self.hub, 'plugin_mesh'):
            try:
                self._mesh = self.hub.plugin_mesh
                self._context.mesh_available = True
                self._context.collaboration_enabled = True
                
                # Register capabilities
                capabilities = self.get_capabilities()
                self._mesh.register_plugin(
                    plugin_name=self.name,
                    plugin_instance=self,
                    capabilities=capabilities
                )
                
                self._context.available_capabilities = [cap.name for cap in capabilities]
                logger.success(f"🕸️ Plugin {self.name} integrated with mesh")
                
            except Exception as e:
                logger.warning(f"Failed to integrate {self.name} with mesh: {e}")

    @abstractmethod
    def get_capabilities(self) -> List[PluginCapability]:
        """
        Return the capabilities this plugin provides.
        
        Must be implemented by each plugin to define what it can do.
        """
        pass

    def discover_plugins_for_capability(self, capability: str) -> List[str]:
        """
        Discover other plugins that can provide a specific capability.
        
        Args:
            capability: The capability to search for
            
        Returns:
            List of plugin names that can provide the capability
        """
        if not self._mesh:
            return []
        
        try:
            nodes = self._mesh.discover_plugins_for_capability(capability)
            return [node.name for node in nodes if node.name != self.name]
        except Exception as e:
            logger.error(f"Failed to discover plugins for {capability}: {e}")
            return []

    def request_collaboration(
        self,
        capability_needed: str,
        context: Dict[str, Any],
        target_plugin: Optional[str] = None,
        priority: float = 0.5
    ) -> Optional[str]:
        """
        Request collaboration from another plugin.
        
        Args:
            capability_needed: The capability being requested
            context: Context data for the collaboration
            target_plugin: Specific plugin to request from (None for auto-selection)
            priority: Request priority (0.0-1.0)
            
        Returns:
            Collaboration request ID if successful
        """
        if not self._mesh:
            logger.warning(f"Plugin {self.name} not connected to mesh")
            return None
        
        try:
            request_id = self._mesh.request_collaboration(
                requesting_plugin=self.name,
                capability_needed=capability_needed,
                context=context,
                target_plugin=target_plugin,
                priority=priority
            )
            
            if request_id:
                self._active_collaborations[request_id] = {
                    "capability": capability_needed,
                    "target": target_plugin,
                    "started_at": datetime.now(),
                    "context": context
                }
                self._context.current_collaborations.append(request_id)
            
            return request_id
            
        except Exception as e:
            logger.error(f"Failed to request collaboration: {e}")
            return None

    def delegate_to_specialist(
        self,
        task_data: Any,
        required_capability: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Any:
        """
        Delegate a task to a specialist plugin that's better suited for it.
        
        Args:
            task_data: The data to process
            required_capability: The capability needed
            context: Optional context information
            
        Returns:
            Result from the specialist plugin
        """
        if not self._mesh:
            logger.warning(f"Plugin {self.name} not connected to mesh - cannot delegate")
            return None
        
        try:
            # Get recommendations for the capability
            recommendations = self._mesh.get_plugin_recommendations(
                capability=required_capability,
                context=context or {}
            )
            
            if not recommendations:
                logger.warning(f"No plugins available for capability: {required_capability}")
                return None
            
            # Use the top recommendation
            best_plugin = recommendations[0]
            plugin_name = best_plugin["plugin_name"]
            
            logger.info(f"🎯 Delegating {required_capability} to {plugin_name} (score: {best_plugin['score']:.2f})")
            
            # Request collaboration
            collaboration_id = self.request_collaboration(
                capability_needed=required_capability,
                context={"task_data": task_data, **(context or {})},
                target_plugin=plugin_name,
                priority=0.7  # High priority for delegation
            )
            
            if collaboration_id:
                # Wait for result (in a real implementation, this would be async)
                # For now, we'll simulate the collaboration
                result = self._simulate_collaboration_result(collaboration_id, task_data)
                return result
            
        except Exception as e:
            logger.error(f"Failed to delegate to specialist: {e}")
            return None

    def join_workflow_chain(self, workflow_id: str, position: int, total_steps: int, context: Dict[str, Any]):
        """
        Join a workflow chain at a specific position.
        
        This method is called by the mesh when this plugin is selected
        for a workflow chain.
        """
        logger.info(f"🔗 Plugin {self.name} joining workflow {workflow_id} at position {position}/{total_steps}")
        
        # Store workflow context
        self._active_collaborations[workflow_id] = {
            "type": "workflow",
            "position": position,
            "total_steps": total_steps,
            "context": context,
            "started_at": datetime.now()
        }

    def execute_capability(
        self,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
        step: Optional[int] = None
    ) -> Any:
        """
        Execute a capability as part of a workflow or collaboration.
        
        This method should be overridden by plugins to provide their
        specific capability implementation.
        """
        logger.info(f"🔧 Executing capability for plugin {self.name}")
        
        # Default implementation - plugins should override this
        return self.process_data(data, context)

    def process_data(self, data: Any, context: Dict[str, Any]) -> Any:
        """
        Default data processing method.
        
        Plugins can override this for simple data processing capabilities.
        """
        # Default passthrough - plugins should implement their own logic
        return data

    # Collaboration event handlers (can be overridden by plugins)
    
    def handle_capability_request(
        self,
        request_id: str,
        requesting_plugin: str,
        capability: str,
        context: Dict[str, Any]
    ) -> bool:
        """
        Handle a capability request from another plugin.
        
        Returns True to accept the request, False to decline.
        """
        # Check if we can handle this capability
        our_capabilities = [cap.name for cap in self.get_capabilities()]
        
        if capability in our_capabilities:
            logger.info(f"🤝 Plugin {self.name} accepting {capability} request from {requesting_plugin}")
            
            # Store collaboration info
            self._active_collaborations[request_id] = {
                "type": "capability_request",
                "requesting_plugin": requesting_plugin,
                "capability": capability,
                "context": context,
                "started_at": datetime.now()
            }
            
            return True
        else:
            logger.debug(f"Plugin {self.name} declining {capability} request - capability not available")
            return False

    def handle_collaboration_offer(self, offer_data: Dict[str, Any]) -> bool:
        """
        Handle a collaboration offer from another plugin.
        
        Returns True to accept the offer, False to decline.
        """
        # Default implementation accepts all offers
        # Plugins can override for more sophisticated logic
        return True

    def handle_data_received(self, data: Any, source_plugin: str, context: Dict[str, Any]):
        """
        Handle data received from another plugin in a collaboration.
        """
        logger.info(f"📨 Plugin {self.name} received data from {source_plugin}")
        
        # Default implementation - plugins should override
        return self.process_data(data, context)

    def on_mesh_event(self, event: Dict[str, Any]):
        """
        Handle mesh events (plugin joins, leaves, etc.).
        
        Plugins can override this to react to mesh changes.
        """
        event_type = event.get("event")
        if event_type == "plugin_joined":
            plugin_name = event.get("plugin")
            capabilities = event.get("capabilities", [])
            logger.debug(f"🔔 Plugin {self.name} notified: {plugin_name} joined with {len(capabilities)} capabilities")

    def on_workflow_assigned(self, workflow_id: str, position: int, total_steps: int, context: Dict[str, Any]):
        """
        Called when this plugin is assigned to a workflow chain.
        """
        self.join_workflow_chain(workflow_id, position, total_steps, context)

    # Performance tracking methods
    
    def record_success(self, duration: timedelta):
        """Record a successful operation."""
        self._success_count += 1
        self._total_response_time += duration

    def record_failure(self, duration: timedelta):
        """Record a failed operation."""
        self._failure_count += 1
        self._total_response_time += duration

    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get performance metrics for this plugin."""
        total_operations = self._success_count + self._failure_count
        
        return {
            "success_rate": self._success_count / total_operations if total_operations > 0 else 0.0,
            "total_operations": total_operations,
            "avg_response_time": (
                self._total_response_time.total_seconds() / total_operations
                if total_operations > 0 else 0.0
            ),
            "active_collaborations": len(self._active_collaborations)
        }

    def get_context(self) -> PluginContext:
        """Get current plugin context."""
        return self._context

    def _simulate_collaboration_result(self, collaboration_id: str, task_data: Any) -> Any:
        """
        Simulate collaboration result for demo purposes.
        
        In a real implementation, this would wait for the actual collaboration
        to complete and return the real result.
        """
        # For demo purposes, just return the task data with a note
        return {
            "original_data": task_data,
            "processed_by": "specialist_plugin",
            "collaboration_id": collaboration_id,
            "note": "This is a simulated collaboration result"
        }

    def __repr__(self):
        return f"IntelligentPlugin({self.name})"