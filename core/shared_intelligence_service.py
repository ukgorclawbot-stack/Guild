"""
Shared Intelligence Service

This service provides a unified intelligence layer that all AAS components can access.
Instead of duplicating intelligence capabilities across Merlin, Maelstrom, plugins, etc.,
they all tap into this shared intelligence hub through IPC/gRPC.

Key Features:
- Centralized intelligence coordination
- Shared contextual awareness
- Cross-component optimization opportunities
- Unified recommendation engine
- Distributed intelligence caching
"""

import json
import time
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass
from loguru import logger

from core.managers import ManagerHub
from core.contextual_intelligence import EnvironmentalContext, OptimizationOpportunity
from core.intelligence_coordinator import TaskIntelligence, AgentIntelligence


@dataclass
class IntelligenceRequest:
    """Request for intelligence services."""

    request_id: str
    component: str  # "merlin", "maelstrom", "plugin:name", etc.
    service_type: str  # "contextual", "task_routing", "optimization", "recommendations"
    parameters: Dict[str, Any]
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class IntelligenceResponse:
    """Response from intelligence services."""

    request_id: str
    success: bool
    data: Dict[str, Any]
    error: Optional[str] = None
    cached: bool = False
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class SharedIntelligenceService:
    """
    Central intelligence service that all AAS components can access.

    This service acts as a hub for all intelligence capabilities, allowing
    components like Merlin, Maelstrom, and plugins to share intelligence
    without duplicating functionality.
    """

    def __init__(self, hub: ManagerHub):
        """Initialize the shared intelligence service."""
        self.hub = hub
        self.active_subscribers: Set[str] = set()
        self.intelligence_cache: Dict[str, Any] = {}
        self.cache_timestamps: Dict[str, datetime] = {}
        self.request_history: List[IntelligenceRequest] = []

        # Intelligence components
        self.contextual_intel = hub.contextual_intelligence
        self.intelligence_coordinator = hub.intelligence
        self.plugin_mesh = hub.plugin_mesh
        self.batch_optimizer = hub.batch_optimizer

        # Service configuration
        self.cache_ttl = timedelta(minutes=5)  # Cache for 5 minutes
        self.max_history = 1000  # Keep last 1000 requests

        logger.info("🧠 Shared Intelligence Service initialized")

    async def process_intelligence_request(
        self, request: IntelligenceRequest
    ) -> IntelligenceResponse:
        """
        Process an intelligence request from any AAS component.

        Args:
            request: The intelligence request

        Returns:
            Intelligence response with requested data
        """
        logger.info(
            f"🧠 Processing intelligence request from {request.component}: {request.service_type}"
        )

        try:
            # Check cache first
            cache_key = self._generate_cache_key(request)
            cached_response = self._get_cached_response(cache_key)
            if cached_response:
                cached_response.request_id = request.request_id
                cached_response.cached = True
                return cached_response

            # Process the request based on service type
            if request.service_type == "contextual":
                data = await self._handle_contextual_request(request)
            elif request.service_type == "task_routing":
                data = await self._handle_task_routing_request(request)
            elif request.service_type == "optimization":
                data = await self._handle_optimization_request(request)
            elif request.service_type == "recommendations":
                data = await self._handle_recommendations_request(request)
            elif request.service_type == "plugin_collaboration":
                data = await self._handle_plugin_collaboration_request(request)
            elif request.service_type == "batch_optimization":
                data = await self._handle_batch_optimization_request(request)
            elif request.service_type == "health_check":
                data = await self._handle_health_check_request(request)
            else:
                raise ValueError(f"Unknown service type: {request.service_type}")

            # Create response
            response = IntelligenceResponse(
                request_id=request.request_id, success=True, data=data
            )

            # Cache the response
            self._cache_response(cache_key, response)

            # Store request history
            self.request_history.append(request)
            if len(self.request_history) > self.max_history:
                self.request_history = self.request_history[-self.max_history :]

            logger.success(f"✅ Intelligence request processed for {request.component}")
            return response

        except Exception as e:
            logger.error(f"❌ Intelligence request failed: {e}")
            return IntelligenceResponse(
                request_id=request.request_id, success=False, data={}, error=str(e)
            )

    async def _handle_contextual_request(
        self, request: IntelligenceRequest
    ) -> Dict[str, Any]:
        """Handle contextual intelligence requests."""
        params = request.parameters

        if params.get("action") == "get_context":
            context = self.contextual_intel.get_environmental_context(
                include_opportunities=params.get("include_opportunities", True)
            )
            return self._serialize_environmental_context(context)

        elif params.get("action") == "get_recommendations":
            recommendations = self.contextual_intel.get_smart_recommendations(
                context=params.get("context")
            )
            return {"recommendations": recommendations}

        elif params.get("action") == "discover_underutilized":
            opportunities = self.contextual_intel.discover_underutilized_resources()
            return {
                "opportunities": [
                    self._serialize_opportunity(opp) for opp in opportunities
                ]
            }

        elif params.get("action") == "usage_patterns":
            patterns = self.contextual_intel.monitor_resource_usage_patterns()
            return patterns

        else:
            raise ValueError(f"Unknown contextual action: {params.get('action')}")

    async def _handle_task_routing_request(
        self, request: IntelligenceRequest
    ) -> Dict[str, Any]:
        """Handle task routing intelligence requests."""
        params = request.parameters

        if params.get("action") == "analyze_task":
            task_id = params.get("task_id")
            task_data = params.get("task_data", {})

            task_intel = self.intelligence_coordinator.analyze_task_for_optimal_routing(
                task_id, task_data
            )
            return self._serialize_task_intelligence(task_intel)

        elif params.get("action") == "get_agent_intelligence":
            agent_name = params.get("agent_name")
            agent_intel = self.intelligence_coordinator.get_agent_intelligence(
                agent_name
            )

            if agent_intel:
                return self._serialize_agent_intelligence(agent_intel)
            else:
                return {"agent_intelligence": None}

        elif params.get("action") == "claim_intelligent":
            requesting_agent = params.get("requesting_agent", "Unknown")
            task_id = params.get("task_id")

            claimed_task, intelligence_report = (
                self.intelligence_coordinator.orchestrate_intelligent_task_claim(
                    task_id=task_id, requesting_agent=requesting_agent
                )
            )

            return {
                "claimed_task": claimed_task,
                "intelligence_report": intelligence_report,
            }

        else:
            raise ValueError(f"Unknown task routing action: {params.get('action')}")

    async def _handle_optimization_request(
        self, request: IntelligenceRequest
    ) -> Dict[str, Any]:
        """Handle optimization intelligence requests."""
        # Get current environmental context for optimization analysis
        context = self.contextual_intel.get_environmental_context(
            include_opportunities=True
        )

        optimization_data = {
            "system_health": context.health_score,
            "optimization_opportunities": [
                self._serialize_opportunity(opp)
                for opp in context.optimization_opportunities
            ],
            "resource_status": [
                {
                    "name": r.name,
                    "usage": r.current_usage,
                    "status": r.status,
                    "optimization_potential": (
                        "high" if r.current_usage < 0.3 else "low"
                    ),
                }
                for r in context.system_resources
            ],
            "cloud_services": [
                {
                    "name": s.name,
                    "provider": s.provider,
                    "estimated_value": s.estimated_value,
                    "setup_required": s.setup_required,
                    "optimization_priority": (
                        "high"
                        if s.estimated_value and s.estimated_value > 50
                        else "medium"
                    ),
                }
                for s in context.cloud_services
            ],
        }

        return optimization_data

    async def _handle_recommendations_request(
        self, request: IntelligenceRequest
    ) -> Dict[str, Any]:
        """Handle recommendation requests."""
        params = request.parameters
        context_type = params.get("context", None)
        component = request.component

        # Get context-aware recommendations
        recommendations = self.contextual_intel.get_smart_recommendations(
            context=context_type
        )

        # Add component-specific recommendations
        component_recommendations = []

        if "merlin" in component.lower():
            component_recommendations.extend(
                self._get_merlin_specific_recommendations()
            )
        elif "maelstrom" in component.lower():
            component_recommendations.extend(
                self._get_maelstrom_specific_recommendations()
            )
        elif "plugin" in component.lower():
            plugin_name = component.split(":")[-1] if ":" in component else "unknown"
            component_recommendations.extend(
                self._get_plugin_specific_recommendations(plugin_name)
            )

        return {
            "general_recommendations": recommendations,
            "component_recommendations": component_recommendations,
            "context": context_type,
            "timestamp": datetime.now().isoformat(),
        }

    async def _handle_plugin_collaboration_request(
        self, request: IntelligenceRequest
    ) -> Dict[str, Any]:
        """Handle plugin collaboration requests."""
        params = request.parameters

        if params.get("action") == "discover_plugins":
            capability = params.get("capability")
            plugins = self.plugin_mesh.discover_plugins_for_capability(capability)

            return {
                "plugins": [
                    {
                        "name": p.name,
                        "capabilities": [c.name for c in p.capabilities],
                        "state": p.state.value,
                        "success_rate": p.success_rate,
                    }
                    for p in plugins
                ]
            }

        elif params.get("action") == "request_collaboration":
            collaboration_id = self.plugin_mesh.request_collaboration(
                requesting_plugin=params.get("requesting_plugin"),
                capability_needed=params.get("capability_needed"),
                context=params.get("context", {}),
                target_plugin=params.get("target_plugin"),
                priority=params.get("priority", 0.5),
            )

            return {"collaboration_id": collaboration_id}

        elif params.get("action") == "mesh_status":
            report = self.plugin_mesh.get_mesh_intelligence_report()
            return report

        else:
            raise ValueError(
                f"Unknown plugin collaboration action: {params.get('action')}"
            )

    async def _handle_batch_optimization_request(
        self, request: IntelligenceRequest
    ) -> Dict[str, Any]:
        """Handle batch optimization requests."""
        params = request.parameters

        if params.get("action") == "predict_configuration":
            tasks = params.get("tasks", [])
            strategy = params.get("strategy", "adaptive")

            prediction = self.batch_optimizer.predict_optimal_batch_configuration(
                tasks=tasks, strategy=strategy
            )

            return {
                "optimal_batch_size": prediction.optimal_batch_size,
                "estimated_processing_time": prediction.estimated_processing_time.total_seconds(),
                "estimated_cost": prediction.estimated_cost,
                "confidence": prediction.confidence,
                "strategy_used": prediction.strategy_used.value,
                "reasoning": prediction.reasoning,
            }

        elif params.get("action") == "optimization_insights":
            insights = self.batch_optimizer.get_optimization_insights()
            return insights

        else:
            raise ValueError(
                f"Unknown batch optimization action: {params.get('action')}"
            )

    async def _handle_health_check_request(
        self, request: IntelligenceRequest
    ) -> Dict[str, Any]:
        """Handle health check requests."""
        context = self.contextual_intel.get_environmental_context(
            include_opportunities=False
        )

        return {
            "service_status": "healthy",
            "system_health": context.health_score,
            "active_subscribers": len(self.active_subscribers),
            "cache_entries": len(self.intelligence_cache),
            "request_history_size": len(self.request_history),
            "uptime_seconds": time.time() - getattr(self, "_start_time", time.time()),
            "components_status": {
                "contextual_intelligence": "active",
                "intelligence_coordinator": "active",
                "plugin_mesh": "active",
                "batch_optimizer": "active",
            },
        }

    def subscribe_component(self, component_id: str) -> bool:
        """Subscribe a component to intelligence updates."""
        self.active_subscribers.add(component_id)
        logger.info(f"📡 Component {component_id} subscribed to intelligence updates")
        return True

    def unsubscribe_component(self, component_id: str) -> bool:
        """Unsubscribe a component from intelligence updates."""
        self.active_subscribers.discard(component_id)
        logger.info(
            f"📡 Component {component_id} unsubscribed from intelligence updates"
        )
        return True

    async def broadcast_intelligence_update(
        self, update_type: str, data: Dict[str, Any]
    ):
        """Broadcast intelligence updates to all subscribed components."""
        if not self.active_subscribers:
            return

        logger.info(
            f"📡 Broadcasting {update_type} to {len(self.active_subscribers)} subscribers"
        )

        # In a real implementation, this would use WebSockets, gRPC streaming, or message queues
        # For now, we'll just log the broadcast
        for subscriber in self.active_subscribers:
            logger.debug(f"📡 Update sent to {subscriber}: {update_type}")

    def get_service_statistics(self) -> Dict[str, Any]:
        """Get service usage statistics."""
        now = datetime.now()
        recent_requests = [
            r for r in self.request_history if (now - r.timestamp) < timedelta(hours=1)
        ]

        component_usage = {}
        service_usage = {}

        for request in recent_requests:
            component_usage[request.component] = (
                component_usage.get(request.component, 0) + 1
            )
            service_usage[request.service_type] = (
                service_usage.get(request.service_type, 0) + 1
            )

        return {
            "total_requests": len(self.request_history),
            "recent_requests_1h": len(recent_requests),
            "active_subscribers": len(self.active_subscribers),
            "cache_entries": len(self.intelligence_cache),
            "cache_hit_rate": self._calculate_cache_hit_rate(),
            "component_usage": component_usage,
            "service_usage": service_usage,
            "uptime_seconds": time.time() - getattr(self, "_start_time", time.time()),
        }

    # Helper methods

    def _generate_cache_key(self, request: IntelligenceRequest) -> str:
        """Generate a cache key for the request."""
        key_data = {
            "service_type": request.service_type,
            "parameters": request.parameters,
        }
        return f"{request.service_type}:{hash(json.dumps(key_data, sort_keys=True))}"

    def _get_cached_response(self, cache_key: str) -> Optional[IntelligenceResponse]:
        """Get cached response if still valid."""
        if cache_key not in self.intelligence_cache:
            return None

        cache_time = self.cache_timestamps.get(cache_key)
        if not cache_time or (datetime.now() - cache_time) > self.cache_ttl:
            # Cache expired
            self.intelligence_cache.pop(cache_key, None)
            self.cache_timestamps.pop(cache_key, None)
            return None

        return self.intelligence_cache[cache_key]

    def _cache_response(self, cache_key: str, response: IntelligenceResponse):
        """Cache a response."""
        self.intelligence_cache[cache_key] = response
        self.cache_timestamps[cache_key] = datetime.now()

    def _calculate_cache_hit_rate(self) -> float:
        """Calculate cache hit rate from recent requests."""
        if len(self.request_history) < 10:
            return 0.0

        recent_requests = self.request_history[-100:]  # Last 100 requests
        cache_hits = sum(
            1 for r in recent_requests if hasattr(r, "cached") and r.cached
        )
        return cache_hits / len(recent_requests)

    def _serialize_environmental_context(
        self, context: EnvironmentalContext
    ) -> Dict[str, Any]:
        """Serialize environmental context for transmission."""
        return {
            "timestamp": context.timestamp.isoformat(),
            "health_score": context.health_score,
            "system_resources": [
                {
                    "name": r.name,
                    "resource_type": r.resource_type.value,
                    "current_usage": r.current_usage,
                    "status": r.status,
                    "unit": r.unit,
                }
                for r in context.system_resources
            ],
            "cloud_services": [
                {
                    "name": s.name,
                    "provider": s.provider,
                    "estimated_value": s.estimated_value,
                    "setup_required": s.setup_required,
                }
                for s in context.cloud_services
            ],
            "optimization_opportunities": [
                self._serialize_opportunity(opp)
                for opp in context.optimization_opportunities
            ],
            "recommendations": context.recommendations,
        }

    def _serialize_opportunity(
        self, opportunity: OptimizationOpportunity
    ) -> Dict[str, Any]:
        """Serialize optimization opportunity."""
        return {
            "id": opportunity.id,
            "title": opportunity.title,
            "description": opportunity.description,
            "potential_benefit": opportunity.potential_benefit,
            "effort_required": opportunity.effort_required,
            "priority": opportunity.priority,
            "estimated_savings": opportunity.estimated_savings,
            "confidence": opportunity.confidence,
        }

    def _serialize_task_intelligence(
        self, task_intel: TaskIntelligence
    ) -> Dict[str, Any]:
        """Serialize task intelligence."""
        return {
            "task_id": task_intel.task_id,
            "complexity_score": task_intel.complexity_score,
            "required_capabilities": task_intel.required_capabilities,
            "estimated_duration": (
                task_intel.estimated_duration.total_seconds()
                if task_intel.estimated_duration
                else None
            ),
            "recommended_agent": task_intel.recommended_agent,
            "confidence": task_intel.confidence,
        }

    def _serialize_agent_intelligence(
        self, agent_intel: AgentIntelligence
    ) -> Dict[str, Any]:
        """Serialize agent intelligence."""
        return {
            "agent_name": agent_intel.agent_name,
            "current_workload": agent_intel.current_workload,
            "success_rate": agent_intel.success_rate,
            "avg_completion_time": agent_intel.avg_completion_time.total_seconds(),
            "specializations": agent_intel.specializations,
            "availability_score": agent_intel.availability_score,
        }

    def _get_merlin_specific_recommendations(self) -> List[str]:
        """Get Merlin-specific recommendations."""
        return [
            "🧙‍♂️ Consider using cost optimization features to reduce LLM expenses",
            "🔮 Enable predictive model selection for better performance",
            "📊 Review usage patterns in the metrics dashboard",
        ]

    def _get_maelstrom_specific_recommendations(self) -> List[str]:
        """Get Maelstrom-specific recommendations."""
        return [
            "🎮 Optimize game automation scripts for better performance",
            "⚡ Consider using batch processing for repetitive tasks",
            "🔄 Enable automatic script synchronization",
        ]

    def _get_plugin_specific_recommendations(self, plugin_name: str) -> List[str]:
        """Get plugin-specific recommendations."""
        return [
            f"🔌 Plugin {plugin_name} could benefit from mesh collaboration",
            "🤝 Consider registering additional capabilities for better discovery",
            "📈 Monitor plugin performance metrics for optimization",
        ]


# Global service instance
_shared_intelligence_service: Optional[SharedIntelligenceService] = None


def get_shared_intelligence_service(
    hub: Optional[ManagerHub] = None,
) -> SharedIntelligenceService:
    """Get or create the shared intelligence service."""
    global _shared_intelligence_service

    if _shared_intelligence_service is None:
        if hub is None:
            hub = ManagerHub.create()
        _shared_intelligence_service = SharedIntelligenceService(hub)
        _shared_intelligence_service._start_time = time.time()

    return _shared_intelligence_service


async def create_intelligence_request(
    component: str,
    service_type: str,
    parameters: Dict[str, Any],
    request_id: Optional[str] = None,
) -> IntelligenceRequest:
    """Helper function to create intelligence requests."""
    if request_id is None:
        request_id = f"{component}-{service_type}-{int(time.time())}"

    return IntelligenceRequest(
        request_id=request_id,
        component=component,
        service_type=service_type,
        parameters=parameters,
    )
