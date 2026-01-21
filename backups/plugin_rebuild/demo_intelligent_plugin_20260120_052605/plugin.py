"""
Demo Intelligent Plugin

This plugin demonstrates how to use the Plugin Intelligence Mesh for
automatic discovery and collaboration with other plugins.

Features demonstrated:
- Automatic capability registration
- Plugin discovery and collaboration requests
- Task delegation to specialist plugins
- Workflow chain participation
- Learning from collaboration outcomes
"""

from typing import Dict, List, Any, Optional
from datetime import timedelta
import time
from loguru import logger

from core.intelligent_plugin_base import IntelligentPluginBase
from core.plugin_intelligence_mesh import PluginCapability


class DemoIntelligentPlugin(IntelligentPluginBase):
    """
    A demo plugin that showcases intelligent mesh capabilities.
    """

    def __init__(self, hub=None):
        super().__init__("demo_intelligent", hub)
        
        # Plugin-specific state
        self.processed_items = 0
        self.collaboration_count = 0
        
        # Initialize mesh integration
        self.initialize_mesh_integration()
        
        logger.info("🎭 Demo Intelligent Plugin initialized")

    def get_capabilities(self) -> List[PluginCapability]:
        """Define the capabilities this plugin provides."""
        return [
            PluginCapability(
                name="text_analysis",
                description="Analyze text for sentiment, keywords, and complexity",
                input_schema={"type": "string"},
                output_schema={
                    "type": "object",
                    "properties": {
                        "sentiment": {"type": "string"},
                        "keywords": {"type": "array"},
                        "complexity": {"type": "number"}
                    }
                },
                complexity_level=0.3,
                estimated_duration=timedelta(seconds=2),
                tags=["nlp", "analysis", "text"]
            ),
            PluginCapability(
                name="data_transformation",
                description="Transform data between different formats",
                input_schema={"type": "any"},
                output_schema={"type": "any"},
                complexity_level=0.4,
                estimated_duration=timedelta(seconds=1),
                tags=["data", "transformation", "format"]
            ),
            PluginCapability(
                name="simple_math",
                description="Perform basic mathematical operations",
                input_schema={
                    "type": "object",
                    "properties": {
                        "operation": {"type": "string"},
                        "values": {"type": "array"}
                    }
                },
                output_schema={"type": "number"},
                complexity_level=0.1,
                estimated_duration=timedelta(milliseconds=100),
                tags=["math", "calculation", "simple"]
            )
        ]

    def process_data(self, data: Any, context: Dict[str, Any]) -> Any:
        """Process data using this plugin's capabilities."""
        start_time = time.time()
        
        try:
            # Determine what type of processing to do based on context
            capability = context.get("capability", "data_transformation")
            
            if capability == "text_analysis":
                result = self._analyze_text(data)
            elif capability == "simple_math":
                result = self._perform_math(data)
            else:
                result = self._transform_data(data)
            
            # Record success
            duration = timedelta(seconds=time.time() - start_time)
            self.record_success(duration)
            self.processed_items += 1
            
            logger.success(f"🎭 Demo plugin processed data: {capability}")
            return result
            
        except Exception as e:
            # Record failure
            duration = timedelta(seconds=time.time() - start_time)
            self.record_failure(duration)
            logger.error(f"Demo plugin failed to process data: {e}")
            return None

    def execute_capability(
        self,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
        step: Optional[int] = None
    ) -> Any:
        """Execute a specific capability."""
        if workflow_id:
            logger.info(f"🔗 Demo plugin executing in workflow {workflow_id}, step {step}")
        
        # Add capability context and process
        return self.process_data(data, context)

    def demonstrate_plugin_discovery(self) -> Dict[str, Any]:
        """Demonstrate discovering other plugins in the mesh."""
        logger.info("🔍 Demonstrating plugin discovery...")
        
        results = {
            "timestamp": time.time(),
            "discoveries": {}
        }
        
        # Look for different types of capabilities
        capabilities_to_find = [
            "text_processing", "image_analysis", "data_validation",
            "code_generation", "testing", "documentation"
        ]
        
        for capability in capabilities_to_find:
            plugins = self.discover_plugins_for_capability(capability)
            results["discoveries"][capability] = plugins
            
            if plugins:
                logger.info(f"   Found {len(plugins)} plugins for {capability}: {', '.join(plugins)}")
            else:
                logger.debug(f"   No plugins found for {capability}")
        
        return results

    def demonstrate_collaboration(self, task_data: Any) -> Any:
        """Demonstrate requesting collaboration from other plugins."""
        logger.info("🤝 Demonstrating plugin collaboration...")
        
        # Try to find a plugin that can handle complex text processing
        collaboration_id = self.request_collaboration(
            capability_needed="advanced_text_processing",
            context={
                "task_data": task_data,
                "requesting_reason": "Task too complex for basic analysis",
                "priority": "high"
            },
            priority=0.8
        )
        
        if collaboration_id:
            self.collaboration_count += 1
            logger.success(f"🎉 Collaboration requested: {collaboration_id}")
            
            # In a real implementation, we'd wait for the result
            # For demo purposes, we'll simulate it
            return {
                "collaboration_id": collaboration_id,
                "status": "requested",
                "original_data": task_data,
                "note": "Collaboration requested from specialist plugin"
            }
        else:
            logger.warning("No plugins available for collaboration")
            return self._fallback_processing(task_data)

    def demonstrate_delegation(self, complex_task: Any) -> Any:
        """Demonstrate delegating a task to a specialist plugin."""
        logger.info("🎯 Demonstrating task delegation...")
        
        # Try to delegate to a specialist
        result = self.delegate_to_specialist(
            task_data=complex_task,
            required_capability="complex_analysis",
            context={
                "delegation_reason": "Task requires specialized analysis",
                "fallback_available": True
            }
        )
        
        if result:
            logger.success("✅ Task successfully delegated")
            return result
        else:
            logger.info("🔄 No specialist available, handling locally")
            return self._fallback_processing(complex_task)

    def get_demo_status(self) -> Dict[str, Any]:
        """Get current status of the demo plugin."""
        performance = self.get_performance_metrics()
        context = self.get_context()
        
        return {
            "plugin_name": self.name,
            "processed_items": self.processed_items,
            "collaboration_count": self.collaboration_count,
            "performance": performance,
            "context": {
                "mesh_available": context.mesh_available,
                "collaboration_enabled": context.collaboration_enabled,
                "available_capabilities": context.available_capabilities,
                "current_collaborations": len(context.current_collaborations)
            },
            "mesh_integration": self._mesh is not None
        }

    # Private helper methods
    
    def _analyze_text(self, text: str) -> Dict[str, Any]:
        """Simple text analysis implementation."""
        if not isinstance(text, str):
            text = str(text)
        
        # Simple sentiment analysis
        positive_words = ["good", "great", "excellent", "amazing", "wonderful"]
        negative_words = ["bad", "terrible", "awful", "horrible", "disappointing"]
        
        text_lower = text.lower()
        positive_count = sum(1 for word in positive_words if word in text_lower)
        negative_count = sum(1 for word in negative_words if word in text_lower)
        
        if positive_count > negative_count:
            sentiment = "positive"
        elif negative_count > positive_count:
            sentiment = "negative"
        else:
            sentiment = "neutral"
        
        # Extract keywords (simple word frequency)
        words = text_lower.split()
        word_freq = {}
        for word in words:
            if len(word) > 3:  # Only consider words longer than 3 characters
                word_freq[word] = word_freq.get(word, 0) + 1
        
        keywords = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:5]
        keywords = [word for word, freq in keywords]
        
        # Calculate complexity (simple metric based on word length and sentence count)
        avg_word_length = sum(len(word) for word in words) / len(words) if words else 0
        sentence_count = text.count('.') + text.count('!') + text.count('?')
        complexity = min(1.0, (avg_word_length / 10) + (sentence_count / 20))
        
        return {
            "sentiment": sentiment,
            "keywords": keywords,
            "complexity": complexity,
            "word_count": len(words),
            "sentence_count": sentence_count
        }

    def _perform_math(self, data: Dict[str, Any]) -> float:
        """Simple math operations."""
        operation = data.get("operation", "sum")
        values = data.get("values", [])
        
        if not values:
            return 0.0
        
        if operation == "sum":
            return sum(values)
        elif operation == "average":
            return sum(values) / len(values)
        elif operation == "max":
            return max(values)
        elif operation == "min":
            return min(values)
        else:
            return sum(values)  # Default to sum

    def _transform_data(self, data: Any) -> Dict[str, Any]:
        """Simple data transformation."""
        return {
            "original_type": type(data).__name__,
            "original_data": data,
            "transformed_at": time.time(),
            "transformation": "demo_transformation",
            "processed_by": self.name
        }

    def _fallback_processing(self, data: Any) -> Dict[str, Any]:
        """Fallback processing when collaboration fails."""
        return {
            "data": data,
            "processed_by": self.name,
            "processing_type": "fallback",
            "note": "Processed locally due to no collaboration available"
        }

    # Mesh event handlers (optional overrides)
    
    def on_mesh_event(self, event: Dict[str, Any]):
        """Handle mesh events with demo-specific logic."""
        super().on_mesh_event(event)
        
        event_type = event.get("event")
        if event_type == "plugin_joined":
            plugin_name = event.get("plugin")
            logger.info(f"🎭 Demo plugin welcomes new plugin: {plugin_name}")

    def handle_capability_request(
        self,
        request_id: str,
        requesting_plugin: str,
        capability: str,
        context: Dict[str, Any]
    ) -> bool:
        """Handle capability requests with demo-specific logic."""
        logger.info(f"🎭 Demo plugin received capability request: {capability} from {requesting_plugin}")
        
        # Use parent class logic but add demo-specific logging
        result = super().handle_capability_request(request_id, requesting_plugin, capability, context)
        
        if result:
            logger.success(f"🎭 Demo plugin accepted collaboration: {request_id}")
        else:
            logger.info(f"🎭 Demo plugin declined collaboration: {request_id}")
        
        return result


# Plugin registration function (called by plugin loader)
def register():
    """Register the demo intelligent plugin."""
    return DemoIntelligentPlugin


# For direct instantiation
def create_plugin(hub=None):
    """Create and return a demo intelligent plugin instance."""
    return DemoIntelligentPlugin(hub=hub)