"""
Intelligence Client Library

This library provides a simple interface for AAS components to access
the Shared Intelligence Service. Components like Merlin, Maelstrom, and
plugins can use this client to get intelligence without implementing
the full intelligence stack themselves.
"""

import asyncio
import json
import requests
import aiohttp
from typing import Dict, List, Optional, Any
from datetime import datetime
from loguru import logger


class IntelligenceClient:
    """
    Client for accessing the AAS Shared Intelligence Service.
    
    This client provides a simple interface for components to access
    intelligence capabilities through REST API calls.
    """

    def __init__(self, 
                 component_name: str,
                 base_url: str = "http://localhost:8000",
                 intelligence_endpoint: str = "/intelligence"):
        """
        Initialize the intelligence client.
        
        Args:
            component_name: Name of the component using this client
            base_url: Base URL of the AAS hub
            intelligence_endpoint: Endpoint path for intelligence services
        """
        self.component_name = component_name
        self.base_url = base_url.rstrip('/')
        self.intelligence_endpoint = intelligence_endpoint
        self.session = None
        
        logger.info(f"🧠 Intelligence client initialized for {component_name}")

    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()

    async def get_contextual_intelligence(self, include_opportunities: bool = True) -> Dict[str, Any]:
        """
        Get contextual intelligence about the system environment.
        
        Args:
            include_opportunities: Whether to include optimization opportunities
            
        Returns:
            Dictionary containing contextual intelligence data
        """
        try:
            url = f"{self.base_url}{self.intelligence_endpoint}/contextual"
            params = {
                "component": self.component_name,
                "include_opportunities": include_opportunities
            }
            
            if self.session:
                async with self.session.get(url, params=params) as response:
                    response.raise_for_status()
                    result = await response.json()
            else:
                response = requests.get(url, params=params)
                response.raise_for_status()
                result = response.json()
            
            logger.debug(f"🌍 Got contextual intelligence for {self.component_name}")
            return result.get("data", {})
            
        except Exception as e:
            logger.error(f"Failed to get contextual intelligence: {e}")
            return {}

    async def get_smart_recommendations(self, context: Optional[str] = None) -> List[str]:
        """
        Get smart recommendations based on current context.
        
        Args:
            context: Optional context filter ("performance", "cost", "security")
            
        Returns:
            List of recommendation strings
        """
        try:
            url = f"{self.base_url}{self.intelligence_endpoint}/recommendations"
            params = {"component": self.component_name}
            if context:
                params["context"] = context
            
            if self.session:
                async with self.session.get(url, params=params) as response:
                    response.raise_for_status()
                    result = await response.json()
            else:
                response = requests.get(url, params=params)
                response.raise_for_status()
                result = response.json()
            
            data = result.get("data", {})
            recommendations = data.get("general_recommendations", [])
            recommendations.extend(data.get("component_recommendations", []))
            
            logger.debug(f"💡 Got {len(recommendations)} recommendations for {self.component_name}")
            return recommendations
            
        except Exception as e:
            logger.error(f"Failed to get recommendations: {e}")
            return []

    async def get_optimization_opportunities(self) -> List[Dict[str, Any]]:
        """
        Get optimization opportunities for the system.
        
        Returns:
            List of optimization opportunity dictionaries
        """
        try:
            url = f"{self.base_url}{self.intelligence_endpoint}/optimization"
            params = {"component": self.component_name}
            
            if self.session:
                async with self.session.get(url, params=params) as response:
                    response.raise_for_status()
                    result = await response.json()
            else:
                response = requests.get(url, params=params)
                response.raise_for_status()
                result = response.json()
            
            data = result.get("data", {})
            opportunities = data.get("optimization_opportunities", [])
            
            logger.debug(f"🚀 Got {len(opportunities)} optimization opportunities for {self.component_name}")
            return opportunities
            
        except Exception as e:
            logger.error(f"Failed to get optimization opportunities: {e}")
            return []

    async def request_intelligent_task_routing(self, 
                                             requesting_agent: str,
                                             task_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Request intelligent task routing.
        
        Args:
            requesting_agent: Name of the agent requesting task routing
            task_id: Optional specific task ID to claim
            
        Returns:
            Dictionary containing task routing results
        """
        try:
            url = f"{self.base_url}{self.intelligence_endpoint}/request"
            payload = {
                "component": self.component_name,
                "service_type": "task_routing",
                "parameters": {
                    "action": "claim_intelligent",
                    "requesting_agent": requesting_agent,
                    "task_id": task_id
                }
            }
            
            if self.session:
                async with self.session.post(url, json=payload) as response:
                    response.raise_for_status()
                    result = await response.json()
            else:
                response = requests.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
            
            logger.debug(f"🎯 Requested intelligent task routing for {requesting_agent}")
            return result.get("data", {})
            
        except Exception as e:
            logger.error(f"Failed to request task routing: {e}")
            return {}

    async def discover_plugin_capabilities(self, capability: str) -> List[Dict[str, Any]]:
        """
        Discover plugins that can provide a specific capability.
        
        Args:
            capability: The capability to search for
            
        Returns:
            List of plugin information dictionaries
        """
        try:
            url = f"{self.base_url}{self.intelligence_endpoint}/request"
            payload = {
                "component": self.component_name,
                "service_type": "plugin_collaboration",
                "parameters": {
                    "action": "discover_plugins",
                    "capability": capability
                }
            }
            
            if self.session:
                async with self.session.post(url, json=payload) as response:
                    response.raise_for_status()
                    result = await response.json()
            else:
                response = requests.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
            
            data = result.get("data", {})
            plugins = data.get("plugins", [])
            
            logger.debug(f"🔌 Discovered {len(plugins)} plugins for capability '{capability}'")
            return plugins
            
        except Exception as e:
            logger.error(f"Failed to discover plugins: {e}")
            return []

    async def request_plugin_collaboration(self,
                                         requesting_plugin: str,
                                         capability_needed: str,
                                         context: Dict[str, Any],
                                         target_plugin: Optional[str] = None) -> str:
        """
        Request collaboration from other plugins.
        
        Args:
            requesting_plugin: Name of the plugin making the request
            capability_needed: The capability being requested
            context: Context data for the collaboration
            target_plugin: Optional specific plugin to request from
            
        Returns:
            Collaboration request ID
        """
        try:
            url = f"{self.base_url}{self.intelligence_endpoint}/request"
            payload = {
                "component": self.component_name,
                "service_type": "plugin_collaboration",
                "parameters": {
                    "action": "request_collaboration",
                    "requesting_plugin": requesting_plugin,
                    "capability_needed": capability_needed,
                    "context": context,
                    "target_plugin": target_plugin
                }
            }
            
            if self.session:
                async with self.session.post(url, json=payload) as response:
                    response.raise_for_status()
                    result = await response.json()
            else:
                response = requests.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
            
            data = result.get("data", {})
            collaboration_id = data.get("collaboration_id", "")
            
            logger.debug(f"🤝 Requested plugin collaboration: {collaboration_id}")
            return collaboration_id
            
        except Exception as e:
            logger.error(f"Failed to request plugin collaboration: {e}")
            return ""

    async def get_batch_optimization(self, 
                                   tasks: List[Dict[str, Any]],
                                   strategy: str = "adaptive") -> Dict[str, Any]:
        """
        Get batch processing optimization recommendations.
        
        Args:
            tasks: List of tasks to optimize
            strategy: Optimization strategy ("cost_optimized", "speed_optimized", "balanced", "adaptive")
            
        Returns:
            Dictionary containing optimization recommendations
        """
        try:
            url = f"{self.base_url}{self.intelligence_endpoint}/request"
            payload = {
                "component": self.component_name,
                "service_type": "batch_optimization",
                "parameters": {
                    "action": "predict_configuration",
                    "tasks": tasks,
                    "strategy": strategy
                }
            }
            
            if self.session:
                async with self.session.post(url, json=payload) as response:
                    response.raise_for_status()
                    result = await response.json()
            else:
                response = requests.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
            
            logger.debug(f"📊 Got batch optimization for {len(tasks)} tasks")
            return result.get("data", {})
            
        except Exception as e:
            logger.error(f"Failed to get batch optimization: {e}")
            return {}

    async def health_check(self) -> Dict[str, Any]:
        """
        Check the health of the intelligence service.
        
        Returns:
            Dictionary containing health status
        """
        try:
            url = f"{self.base_url}{self.intelligence_endpoint}/health"
            params = {"component": self.component_name}
            
            if self.session:
                async with self.session.get(url, params=params) as response:
                    response.raise_for_status()
                    result = await response.json()
            else:
                response = requests.get(url, params=params)
                response.raise_for_status()
                result = response.json()
            
            return result.get("data", {})
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {"service_status": "error", "error": str(e)}

    # Synchronous convenience methods for components that don't use async

    def get_contextual_intelligence_sync(self, include_opportunities: bool = True) -> Dict[str, Any]:
        """Synchronous version of get_contextual_intelligence."""
        try:
            return asyncio.run(self.get_contextual_intelligence(include_opportunities))
        except Exception as e:
            logger.error(f"Sync contextual intelligence failed: {e}")
            return {}

    def get_smart_recommendations_sync(self, context: Optional[str] = None) -> List[str]:
        """Synchronous version of get_smart_recommendations."""
        try:
            return asyncio.run(self.get_smart_recommendations(context))
        except Exception as e:
            logger.error(f"Sync recommendations failed: {e}")
            return []

    def get_optimization_opportunities_sync(self) -> List[Dict[str, Any]]:
        """Synchronous version of get_optimization_opportunities."""
        try:
            return asyncio.run(self.get_optimization_opportunities())
        except Exception as e:
            logger.error(f"Sync optimization opportunities failed: {e}")
            return []

    def health_check_sync(self) -> Dict[str, Any]:
        """Synchronous version of health_check."""
        try:
            return asyncio.run(self.health_check())
        except Exception as e:
            logger.error(f"Sync health check failed: {e}")
            return {"service_status": "error", "error": str(e)}


class MerlinIntelligenceClient(IntelligenceClient):
    """Specialized intelligence client for Merlin."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        super().__init__("merlin", base_url)

    async def get_cost_optimization_recommendations(self) -> List[str]:
        """Get cost optimization recommendations specific to Merlin."""
        recommendations = await self.get_smart_recommendations(context="cost")
        return [r for r in recommendations if "cost" in r.lower() or "llm" in r.lower()]

    async def get_model_selection_recommendations(self) -> Dict[str, Any]:
        """Get model selection recommendations for Merlin."""
        context_data = await self.get_contextual_intelligence()
        
        # Extract relevant information for model selection
        system_resources = context_data.get("system_resources", [])
        cpu_usage = next((r["current_usage"] for r in system_resources if r["name"] == "CPU"), 0.5)
        memory_usage = next((r["current_usage"] for r in system_resources if r["name"] == "Memory"), 0.5)
        
        recommendations = {
            "recommended_strategy": "balanced",
            "system_load": {
                "cpu": cpu_usage,
                "memory": memory_usage
            },
            "suggestions": []
        }
        
        if cpu_usage > 0.8:
            recommendations["recommended_strategy"] = "cost_optimized"
            recommendations["suggestions"].append("High CPU usage - consider using smaller models")
        elif cpu_usage < 0.3:
            recommendations["recommended_strategy"] = "speed_optimized"
            recommendations["suggestions"].append("Low CPU usage - can handle larger models")
        
        return recommendations


class MaelstromIntelligenceClient(IntelligenceClient):
    """Specialized intelligence client for Maelstrom."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        super().__init__("maelstrom", base_url)

    async def get_automation_optimization_recommendations(self) -> List[str]:
        """Get automation optimization recommendations specific to Maelstrom."""
        recommendations = await self.get_smart_recommendations(context="performance")
        return [r for r in recommendations if "automation" in r.lower() or "script" in r.lower()]

    async def get_batch_processing_recommendations(self, tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Get batch processing recommendations for Maelstrom tasks."""
        return await self.get_batch_optimization(tasks, strategy="adaptive")


class PluginIntelligenceClient(IntelligenceClient):
    """Specialized intelligence client for plugins."""

    def __init__(self, plugin_name: str, base_url: str = "http://localhost:8000"):
        super().__init__(f"plugin:{plugin_name}", base_url)
        self.plugin_name = plugin_name

    async def register_capabilities(self, capabilities: List[str]) -> bool:
        """Register plugin capabilities with the intelligence mesh."""
        try:
            # This would normally register capabilities through the mesh
            logger.info(f"🔌 Registering capabilities for {self.plugin_name}: {capabilities}")
            return True
        except Exception as e:
            logger.error(f"Failed to register capabilities: {e}")
            return False

    async def find_collaboration_partners(self, capability: str) -> List[Dict[str, Any]]:
        """Find other plugins that can collaborate on a capability."""
        return await self.discover_plugin_capabilities(capability)

    async def request_help(self, capability_needed: str, context: Dict[str, Any]) -> str:
        """Request help from other plugins."""
        return await self.request_plugin_collaboration(
            requesting_plugin=self.plugin_name,
            capability_needed=capability_needed,
            context=context
        )


# Convenience functions for quick access
def create_merlin_client(base_url: str = "http://localhost:8000") -> MerlinIntelligenceClient:
    """Create a Merlin intelligence client."""
    return MerlinIntelligenceClient(base_url)


def create_maelstrom_client(base_url: str = "http://localhost:8000") -> MaelstromIntelligenceClient:
    """Create a Maelstrom intelligence client."""
    return MaelstromIntelligenceClient(base_url)


def create_plugin_client(plugin_name: str, base_url: str = "http://localhost:8000") -> PluginIntelligenceClient:
    """Create a plugin intelligence client."""
    return PluginIntelligenceClient(plugin_name, base_url)


# Simple synchronous interface for components that don't need async
class SimpleIntelligenceClient:
    """Simple synchronous interface to intelligence services."""

    def __init__(self, component_name: str, base_url: str = "http://localhost:8000"):
        self.client = IntelligenceClient(component_name, base_url)

    def get_recommendations(self, context: Optional[str] = None) -> List[str]:
        """Get smart recommendations."""
        return self.client.get_smart_recommendations_sync(context)

    def get_system_status(self) -> Dict[str, Any]:
        """Get system status and health."""
        return self.client.get_contextual_intelligence_sync(include_opportunities=False)

    def get_optimization_opportunities(self) -> List[Dict[str, Any]]:
        """Get optimization opportunities."""
        return self.client.get_optimization_opportunities_sync()

    def health_check_sync(self) -> Dict[str, Any]:
        """Get health check results."""
        return self.client.health_check_sync()

    def is_healthy(self) -> bool:
        """Check if the intelligence service is healthy."""
        health = self.client.health_check_sync()
        return health.get("service_status") == "healthy"