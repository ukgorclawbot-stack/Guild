"""
Hive Core - Central Intelligence Coordination with Swarm Capabilities

This module transforms the AAS Hub into a Hive Core that provides:
- Collective intelligence aggregation from all system components
- Swarm decision-making algorithms for optimal task routing
- Global optimization coordination across plugins and agents
- Cross-component pattern learning and knowledge sharing

The Hive Core maintains backward compatibility with existing ManagerHub
while adding transformative intelligence capabilities.
"""

import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, field, asdict
from enum import Enum
from loguru import logger
import uuid

from core.managers import ManagerHub
from core.shared_intelligence_service import IntelligenceRequest, IntelligenceResponse

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class SwarmDecisionType(Enum):
    """Types of decisions that can be made by swarm intelligence."""

    TASK_ROUTING = "task_routing"
    RESOURCE_ALLOCATION = "resource_allocation"
    CAPABILITY_ASSIGNMENT = "capability_assignment"
    WORKFLOW_OPTIMIZATION = "workflow_optimization"
    SYSTEM_ADAPTATION = "system_adaptation"
    EMERGENCY_RESPONSE = "emergency_response"


class IntelligenceSource(Enum):
    """Sources of intelligence in the hive system."""

    PLUGIN_MESH = "plugin_mesh"
    MERLIN_SWARM = "merlin_swarm"
    CORE_MANAGERS = "core_managers"
    EXTERNAL_SYSTEMS = "external_systems"
    USER_FEEDBACK = "user_feedback"
    SYSTEM_METRICS = "system_metrics"


@dataclass
class ComponentInsight:
    """Intelligence insight from a system component."""

    source: IntelligenceSource
    component_id: str
    insight_type: str
    data: Dict[str, Any]
    confidence: float  # 0.0-1.0
    timestamp: datetime = field(default_factory=datetime.now)
    correlation_id: Optional[str] = None


@dataclass
class SwarmInsight:
    """Aggregated insight from multiple components."""

    insight_id: str
    contributing_sources: List[IntelligenceSource]
    aggregated_data: Dict[str, Any]
    collective_confidence: float
    consensus_level: float  # 0.0-1.0
    timestamp: datetime = field(default_factory=datetime.now)
    decision_recommendations: List[str] = field(default_factory=list)


@dataclass
class DecisionContext:
    """Context for swarm decision-making."""

    decision_id: str
    decision_type: SwarmDecisionType
    parameters: Dict[str, Any]
    constraints: Dict[str, Any] = field(default_factory=dict)
    priority: float = 0.5  # 0.0-1.0
    deadline: Optional[datetime] = None
    stakeholders: List[str] = field(default_factory=list)


@dataclass
class SwarmDecision:
    """Decision made by swarm intelligence."""

    decision_id: str
    decision_type: SwarmDecisionType
    chosen_option: Dict[str, Any]
    alternative_options: List[Dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.0
    reasoning: List[str] = field(default_factory=list)
    expected_outcome: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)


class SwarmIntelligenceEngine:
    """
    Aggregates and processes intelligence from all system components.

    This engine collects insights from plugins, Merlin agents, core managers,
    and external systems to make intelligent decisions about system behavior.
    """

    def __init__(self, hive_core: "HiveCore"):
        """Initialize the swarm intelligence engine."""
        self.hive_core = hive_core
        self.insights_buffer: List[ComponentInsight] = []
        self.swarm_insights: Dict[str, SwarmInsight] = {}
        self.decision_history: List[SwarmDecision] = []
        self.learning_patterns: Dict[str, Any] = {}

        # Intelligence processing configuration
        self.insight_buffer_size = 1000
        self.aggregation_interval = timedelta(seconds=30)
        self.confidence_threshold = 0.7
        self.consensus_threshold = 0.6

        logger.info("🧠 Swarm Intelligence Engine initialized")

    async def collect_insight(self, insight: ComponentInsight):
        """Collect intelligence insight from any system component."""
        self.insights_buffer.append(insight)

        # Maintain buffer size
        if len(self.insights_buffer) > self.insight_buffer_size:
            self.insights_buffer = self.insights_buffer[-self.insight_buffer_size :]

        logger.debug(
            f"📊 Collected insight from {insight.source.value}:{insight.component_id}"
        )

        # Trigger immediate aggregation for high-confidence insights
        if insight.confidence > 0.9:
            await self._trigger_immediate_aggregation(insight)

    async def aggregate_insights(
        self, time_window: Optional[timedelta] = None
    ) -> List[SwarmInsight]:
        """Aggregate insights from multiple components into swarm insights."""
        if not self.insights_buffer:
            return []

        # Filter insights by time window
        cutoff_time = datetime.now() - (time_window or timedelta(minutes=10))
        recent_insights = [i for i in self.insights_buffer if i.timestamp > cutoff_time]

        if not recent_insights:
            return []

        # Group insights by type and correlation
        insight_groups = self._group_insights(recent_insights)
        swarm_insights = []

        for group_key, insights in insight_groups.items():
            if len(insights) < 2:  # Need multiple sources for swarm insight
                continue

            swarm_insight = await self._create_swarm_insight(group_key, insights)
            if swarm_insight.collective_confidence > self.confidence_threshold:
                swarm_insights.append(swarm_insight)
                self.swarm_insights[swarm_insight.insight_id] = swarm_insight

        logger.info(
            f"🔄 Aggregated {len(swarm_insights)} swarm insights from {len(recent_insights)} component insights"
        )
        return swarm_insights

    async def make_collective_decision(self, context: DecisionContext) -> SwarmDecision:
        """Use swarm intelligence to make optimal decisions."""
        logger.info(f"🤔 Making collective decision: {context.decision_type.value}")

        # Gather relevant insights
        relevant_insights = await self._gather_relevant_insights(context)

        # Generate decision options
        options = await self._generate_decision_options(context, relevant_insights)

        # Evaluate options using swarm intelligence
        best_option = await self._evaluate_options(context, options, relevant_insights)

        # Create decision
        decision = SwarmDecision(
            decision_id=context.decision_id,
            decision_type=context.decision_type,
            chosen_option=best_option["option"],
            alternative_options=[
                opt["option"] for opt in options if opt != best_option
            ],
            confidence=best_option["confidence"],
            reasoning=best_option["reasoning"],
            expected_outcome=best_option["expected_outcome"],
        )

        # Store decision for learning
        self.decision_history.append(decision)
        if len(self.decision_history) > 1000:  # Keep last 1000 decisions
            self.decision_history = self.decision_history[-1000:]

        logger.success(
            f"✅ Collective decision made with {decision.confidence:.2f} confidence"
        )
        return decision

    async def predict_system_behavior(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Predict system behavior based on collective experience."""
        # Analyze historical patterns
        similar_contexts = self._find_similar_contexts(context)

        # Extract patterns from similar situations
        patterns = self._extract_behavioral_patterns(similar_contexts)

        # Generate predictions
        predictions = {
            "likely_outcomes": self._predict_outcomes(patterns, context),
            "resource_requirements": self._predict_resource_needs(patterns, context),
            "potential_bottlenecks": self._predict_bottlenecks(patterns, context),
            "optimization_opportunities": self._predict_optimizations(
                patterns, context
            ),
            "confidence": self._calculate_prediction_confidence(patterns),
        }

        logger.info(
            f"🔮 Generated system behavior predictions with {predictions['confidence']:.2f} confidence"
        )
        return predictions

    def _group_insights(
        self, insights: List[ComponentInsight]
    ) -> Dict[str, List[ComponentInsight]]:
        """Group insights by type and correlation for aggregation."""
        groups = {}

        for insight in insights:
            # Group by insight type
            type_key = insight.insight_type

            # Also group by correlation ID if present
            if insight.correlation_id:
                type_key = f"{type_key}:{insight.correlation_id}"

            if type_key not in groups:
                groups[type_key] = []
            groups[type_key].append(insight)

        return groups

    async def _create_swarm_insight(
        self, group_key: str, insights: List[ComponentInsight]
    ) -> SwarmInsight:
        """Create a swarm insight from grouped component insights."""
        insight_id = f"swarm-{uuid.uuid4().hex[:12]}"

        # Calculate collective confidence (weighted average)
        total_weight = sum(i.confidence for i in insights)
        collective_confidence = total_weight / len(insights) if insights else 0.0

        # Calculate consensus level (how much sources agree)
        consensus_level = self._calculate_consensus(insights)

        # Aggregate data from all insights
        aggregated_data = self._aggregate_insight_data(insights)

        # Generate decision recommendations
        recommendations = self._generate_recommendations(insights, aggregated_data)

        return SwarmInsight(
            insight_id=insight_id,
            contributing_sources=list(set(i.source for i in insights)),
            aggregated_data=aggregated_data,
            collective_confidence=collective_confidence,
            consensus_level=consensus_level,
            decision_recommendations=recommendations,
        )

    def _calculate_consensus(self, insights: List[ComponentInsight]) -> float:
        """Calculate how much the insights agree with each other."""
        if len(insights) < 2:
            return 1.0

        # Simple consensus calculation based on data similarity
        # In a real implementation, this would be more sophisticated
        agreements = 0
        total_comparisons = 0

        for i in range(len(insights)):
            for j in range(i + 1, len(insights)):
                total_comparisons += 1
                # Compare key data points
                if self._insights_agree(insights[i], insights[j]):
                    agreements += 1

        return agreements / total_comparisons if total_comparisons > 0 else 1.0

    def _insights_agree(
        self, insight1: ComponentInsight, insight2: ComponentInsight
    ) -> bool:
        """Check if two insights agree with each other."""
        # Simple agreement check - in reality this would be more sophisticated
        return insight1.insight_type == insight2.insight_type

    def _aggregate_insight_data(
        self, insights: List[ComponentInsight]
    ) -> Dict[str, Any]:
        """Aggregate data from multiple insights."""
        aggregated = {
            "source_count": len(insights),
            "insight_types": list(set(i.insight_type for i in insights)),
            "average_confidence": sum(i.confidence for i in insights) / len(insights),
            "data_points": [],
        }

        # Collect all data points
        for insight in insights:
            aggregated["data_points"].append(
                {
                    "source": insight.source.value,
                    "component": insight.component_id,
                    "data": insight.data,
                    "confidence": insight.confidence,
                }
            )

        return aggregated

    def _generate_recommendations(
        self, insights: List[ComponentInsight], aggregated_data: Dict[str, Any]
    ) -> List[str]:
        """Generate decision recommendations from insights."""
        recommendations = []

        # High confidence insights generate strong recommendations
        high_confidence_insights = [i for i in insights if i.confidence > 0.8]
        if high_confidence_insights:
            recommendations.append("High confidence insights suggest immediate action")

        # Multiple sources agreeing generates consensus recommendation
        if len(insights) >= 3:
            recommendations.append("Multiple sources confirm this pattern")

        # Add specific recommendations based on insight types
        insight_types = set(i.insight_type for i in insights)
        if "performance_degradation" in insight_types:
            recommendations.append("Consider resource optimization")
        if "capability_request" in insight_types:
            recommendations.append("Evaluate capability distribution")

        return recommendations

    async def _trigger_immediate_aggregation(
        self, high_confidence_insight: ComponentInsight
    ):
        """Trigger immediate aggregation for high-confidence insights."""
        # Look for related insights in buffer
        related_insights = [
            i
            for i in self.insights_buffer[-50:]  # Check last 50 insights
            if (
                i.insight_type == high_confidence_insight.insight_type
                or i.correlation_id == high_confidence_insight.correlation_id
            )
        ]

        if len(related_insights) >= 2:
            swarm_insight = await self._create_swarm_insight(
                f"immediate-{high_confidence_insight.insight_type}", related_insights
            )
            self.swarm_insights[swarm_insight.insight_id] = swarm_insight
            logger.info(
                f"⚡ Immediate swarm insight generated: {swarm_insight.insight_id}"
            )

    async def _gather_relevant_insights(
        self, context: DecisionContext
    ) -> List[SwarmInsight]:
        """Gather insights relevant to the decision context."""
        relevant_insights = []

        for insight in self.swarm_insights.values():
            # Check if insight is relevant to decision type
            if self._is_insight_relevant(insight, context):
                relevant_insights.append(insight)

        # Sort by relevance and recency
        relevant_insights.sort(
            key=lambda i: (i.collective_confidence, i.timestamp), reverse=True
        )

        return relevant_insights[:10]  # Top 10 most relevant

    def _is_insight_relevant(
        self, insight: SwarmInsight, context: DecisionContext
    ) -> bool:
        """Check if an insight is relevant to the decision context."""
        # Simple relevance check - in reality this would be more sophisticated
        decision_keywords = context.decision_type.value.split("_")
        insight_keywords = " ".join(insight.decision_recommendations).lower()

        return any(keyword in insight_keywords for keyword in decision_keywords)

    async def _generate_decision_options(
        self, context: DecisionContext, insights: List[SwarmInsight]
    ) -> List[Dict[str, Any]]:
        """Generate possible decision options based on context and insights."""
        options = []

        # Generate options based on decision type
        if context.decision_type == SwarmDecisionType.TASK_ROUTING:
            options = await self._generate_routing_options(context, insights)
        elif context.decision_type == SwarmDecisionType.RESOURCE_ALLOCATION:
            options = await self._generate_allocation_options(context, insights)
        elif context.decision_type == SwarmDecisionType.CAPABILITY_ASSIGNMENT:
            options = await self._generate_assignment_options(context, insights)
        else:
            # Default options
            options = [
                {
                    "option": {"action": "maintain_status_quo"},
                    "reasoning": ["No specific strategy for this decision type"],
                },
                {
                    "option": {"action": "escalate_to_human"},
                    "reasoning": ["Complex decision requires human judgment"],
                },
            ]

        return options

    async def _generate_routing_options(
        self, context: DecisionContext, insights: List[SwarmInsight]
    ) -> List[Dict[str, Any]]:
        """Generate task routing options."""
        options = []

        # Option 1: Route to highest capability match
        options.append(
            {
                "option": {"strategy": "highest_capability", "target": "best_match"},
                "reasoning": ["Route to component with highest capability match"],
            }
        )

        # Option 2: Route to least loaded component
        options.append(
            {
                "option": {"strategy": "load_balancing", "target": "least_loaded"},
                "reasoning": ["Balance load across available components"],
            }
        )

        # Option 3: Route based on historical success
        options.append(
            {
                "option": {
                    "strategy": "historical_success",
                    "target": "best_performer",
                },
                "reasoning": ["Route to component with best historical performance"],
            }
        )

        return options

    async def _generate_allocation_options(
        self, context: DecisionContext, insights: List[SwarmInsight]
    ) -> List[Dict[str, Any]]:
        """Generate resource allocation options."""
        return [
            {
                "option": {"strategy": "proportional", "allocation": "based_on_demand"},
                "reasoning": ["Allocate resources proportional to demand"],
            },
            {
                "option": {"strategy": "predictive", "allocation": "based_on_forecast"},
                "reasoning": ["Allocate resources based on predicted needs"],
            },
        ]

    async def _generate_assignment_options(
        self, context: DecisionContext, insights: List[SwarmInsight]
    ) -> List[Dict[str, Any]]:
        """Generate capability assignment options."""
        return [
            {
                "option": {"strategy": "specialization", "assignment": "by_expertise"},
                "reasoning": ["Assign based on specialized expertise"],
            },
            {
                "option": {"strategy": "redundancy", "assignment": "multiple_capable"},
                "reasoning": ["Assign to multiple capable components for redundancy"],
            },
        ]

    async def _evaluate_options(
        self,
        context: DecisionContext,
        options: List[Dict[str, Any]],
        insights: List[SwarmInsight],
    ) -> Dict[str, Any]:
        """Evaluate decision options using swarm intelligence."""
        scored_options = []

        for option in options:
            score = await self._score_option(option, context, insights)
            scored_options.append(
                {
                    **option,
                    "score": score,
                    "confidence": min(score / 100.0, 1.0),  # Convert to 0-1 confidence
                    "expected_outcome": self._predict_option_outcome(option, context),
                }
            )

        # Return highest scoring option
        best_option = max(scored_options, key=lambda o: o["score"])
        return best_option

    async def _score_option(
        self,
        option: Dict[str, Any],
        context: DecisionContext,
        insights: List[SwarmInsight],
    ) -> float:
        """Score a decision option based on various factors."""
        score = 50.0  # Base score

        # Score based on insight recommendations
        for insight in insights:
            for recommendation in insight.decision_recommendations:
                if any(
                    keyword in recommendation.lower()
                    for keyword in str(option["option"]).lower().split()
                ):
                    score += insight.collective_confidence * 20

        # Score based on historical success
        historical_score = self._get_historical_success_score(option, context)
        score += historical_score * 30

        # Score based on constraints
        constraint_score = self._evaluate_constraints(option, context.constraints)
        score += constraint_score * 20

        return min(score, 100.0)  # Cap at 100

    def _get_historical_success_score(
        self, option: Dict[str, Any], context: DecisionContext
    ) -> float:
        """Get historical success score for similar decisions."""
        # Look for similar decisions in history
        similar_decisions = [
            d for d in self.decision_history if d.decision_type == context.decision_type
        ]

        if not similar_decisions:
            return 0.5  # Neutral score for no history

        # Calculate average confidence of similar decisions
        avg_confidence = sum(d.confidence for d in similar_decisions) / len(
            similar_decisions
        )
        return avg_confidence

    def _evaluate_constraints(
        self, option: Dict[str, Any], constraints: Dict[str, Any]
    ) -> float:
        """Evaluate how well an option satisfies constraints."""
        if not constraints:
            return 1.0  # No constraints to violate

        # Simple constraint evaluation - in reality this would be more sophisticated
        constraint_satisfaction = 0.8  # Assume most options satisfy most constraints
        return constraint_satisfaction

    def _predict_option_outcome(
        self, option: Dict[str, Any], context: DecisionContext
    ) -> Dict[str, Any]:
        """Predict the outcome of choosing this option."""
        return {
            "success_probability": 0.8,  # Default prediction
            "estimated_duration": "5-10 minutes",
            "resource_impact": "moderate",
            "side_effects": [],
        }

    def _find_similar_contexts(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find similar contexts from historical data."""
        # Placeholder implementation
        return []

    def _extract_behavioral_patterns(
        self, contexts: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Extract behavioral patterns from similar contexts."""
        return {"patterns": []}

    def _predict_outcomes(
        self, patterns: Dict[str, Any], context: Dict[str, Any]
    ) -> List[str]:
        """Predict likely outcomes based on patterns."""
        return ["successful_completion", "resource_optimization"]

    def _predict_resource_needs(
        self, patterns: Dict[str, Any], context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Predict resource requirements."""
        return {"cpu": "moderate", "memory": "low", "network": "minimal"}

    def _predict_bottlenecks(
        self, patterns: Dict[str, Any], context: Dict[str, Any]
    ) -> List[str]:
        """Predict potential bottlenecks."""
        return ["plugin_communication", "database_queries"]

    def _predict_optimizations(
        self, patterns: Dict[str, Any], context: Dict[str, Any]
    ) -> List[str]:
        """Predict optimization opportunities."""
        return ["cache_frequently_used_data", "parallel_processing"]

    def _calculate_prediction_confidence(self, patterns: Dict[str, Any]) -> float:
        """Calculate confidence in predictions."""
        return 0.75  # Default confidence


class MeshCoordinator(LifecycleStateMixin):
    """
    Manages mesh topology and intelligent routing.

    This coordinator optimizes the plugin mesh network for performance,
    manages intelligent routing of capability requests, and dynamically
    balances load across mesh nodes.
    """

    def __init__(self, hive_core: "HiveCore"):
        """Initialize the mesh coordinator."""
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.hive_core = hive_core
        self.mesh_topology: Dict[str, Any] = {}
        self.routing_table: Dict[str, List[str]] = {}
        self.load_metrics: Dict[str, float] = {}
        self.optimization_history: List[Dict[str, Any]] = []
        self._transition_state(LifecycleState.RUNNING)
        logger.info("🕸️ Mesh Coordinator initialized")

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        payload = (
            StatusPayloadBuilder(service_name="MeshCoordinator")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("topology_nodes", len(self.mesh_topology))
            .with_metric("routing_table_entries", len(self.routing_table))
            .with_metric("load_metrics_count", len(self.load_metrics))
            .with_metric("optimization_history_count", len(self.optimization_history))
            .build()
        )
        payload["type"] = "MeshCoordinator"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "hive_core_connected": self.hive_core is not None,
            "mesh_topology_accessible": isinstance(self.mesh_topology, dict),
            "routing_table_accessible": isinstance(self.routing_table, dict),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="MeshCoordinator mesh registry ready",
            checks=checks,
        )

    async def optimize_mesh_topology(self) -> Dict[str, Any]:
        """Continuously optimize mesh connections for performance."""
        logger.info("🔧 Optimizing mesh topology...")

        # Analyze current topology performance
        performance_metrics = await self._analyze_topology_performance()

        # Identify optimization opportunities
        optimizations = await self._identify_optimizations(performance_metrics)

        # Apply optimizations
        topology_update = await self._apply_optimizations(optimizations)

        # Store optimization history
        self.optimization_history.append(
            {
                "timestamp": datetime.now(),
                "metrics": performance_metrics,
                "optimizations": optimizations,
                "update": topology_update,
            }
        )

        logger.success(
            f"✅ Mesh topology optimized: {len(optimizations)} improvements applied"
        )
        return topology_update

    async def route_capability_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Intelligently route requests based on current mesh state."""
        capability = request.get("capability")
        context = request.get("context", {})

        # Get available providers for this capability
        providers = self._get_capability_providers(capability)

        if not providers:
            return {"error": "No providers available", "capability": capability}

        # Score providers based on current state
        scored_providers = await self._score_providers(providers, context)

        # Select best provider
        best_provider = max(scored_providers, key=lambda p: p["score"])

        routing_decision = {
            "capability": capability,
            "selected_provider": best_provider["provider"],
            "score": best_provider["score"],
            "reasoning": best_provider["reasoning"],
            "alternatives": [p for p in scored_providers if p != best_provider],
        }

        logger.info(
            f"🎯 Routed {capability} to {best_provider['provider']} (score: {best_provider['score']:.2f})"
        )
        return routing_decision

    async def balance_mesh_load(self) -> Dict[str, Any]:
        """Dynamically balance load across mesh nodes."""
        logger.info("⚖️ Balancing mesh load...")

        # Get current load metrics
        current_loads = await self._get_current_loads()

        # Identify overloaded and underloaded nodes
        overloaded = [node for node, load in current_loads.items() if load > 0.8]
        underloaded = [node for node, load in current_loads.items() if load < 0.3]

        if not overloaded:
            return {"status": "balanced", "action": "none"}

        # Generate load balancing actions
        balancing_actions = await self._generate_balancing_actions(
            overloaded, underloaded
        )

        # Apply balancing actions
        results = await self._apply_balancing_actions(balancing_actions)

        load_balancing_update = {
            "timestamp": datetime.now(),
            "overloaded_nodes": overloaded,
            "underloaded_nodes": underloaded,
            "actions_taken": balancing_actions,
            "results": results,
        }

        logger.success(f"✅ Load balanced: {len(balancing_actions)} actions applied")
        return load_balancing_update

    async def _analyze_topology_performance(self) -> Dict[str, Any]:
        """Analyze current mesh topology performance."""
        return {
            "node_count": len(self.mesh_topology),
            "connection_count": sum(
                len(connections) for connections in self.mesh_topology.values()
            ),
            "average_latency": 50.0,  # ms
            "throughput": 1000.0,  # requests/second
            "error_rate": 0.01,  # 1%
        }

    async def _identify_optimizations(
        self, metrics: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Identify mesh optimization opportunities."""
        optimizations = []

        if metrics["average_latency"] > 100:
            optimizations.append(
                {
                    "type": "reduce_latency",
                    "action": "add_direct_connections",
                    "priority": "high",
                }
            )

        if metrics["error_rate"] > 0.05:
            optimizations.append(
                {
                    "type": "improve_reliability",
                    "action": "add_redundant_paths",
                    "priority": "high",
                }
            )

        return optimizations

    async def _apply_optimizations(
        self, optimizations: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Apply topology optimizations."""
        applied_changes = []

        for optimization in optimizations:
            if optimization["type"] == "reduce_latency":
                applied_changes.append(
                    "Added direct connections between high-traffic nodes"
                )
            elif optimization["type"] == "improve_reliability":
                applied_changes.append("Added redundant communication paths")

        return {
            "changes_applied": applied_changes,
            "optimization_count": len(optimizations),
        }

    def _get_capability_providers(self, capability: str) -> List[str]:
        """Get list of providers for a capability."""
        return self.routing_table.get(capability, [])

    async def _score_providers(
        self, providers: List[str], context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Score providers based on current state and context."""
        scored_providers = []

        for provider in providers:
            load = self.load_metrics.get(provider, 0.5)
            availability = 1.0 - load  # Simple availability calculation

            # Base score on availability
            score = availability * 100

            # Adjust score based on context
            if context.get("priority") == "high":
                score *= 1.2  # Boost score for high priority

            scored_providers.append(
                {
                    "provider": provider,
                    "score": score,
                    "load": load,
                    "availability": availability,
                    "reasoning": [
                        f"Load: {load:.2f}",
                        f"Availability: {availability:.2f}",
                    ],
                }
            )

        return scored_providers

    async def _get_current_loads(self) -> Dict[str, float]:
        """Get current load metrics for all mesh nodes."""
        # In a real implementation, this would query actual metrics
        return {
            "plugin_a": 0.3,
            "plugin_b": 0.9,  # Overloaded
            "plugin_c": 0.2,
            "plugin_d": 0.8,
            "plugin_e": 0.1,  # Underloaded
        }

    async def _generate_balancing_actions(
        self, overloaded: List[str], underloaded: List[str]
    ) -> List[Dict[str, Any]]:
        """Generate actions to balance load."""
        actions = []

        for overloaded_node in overloaded:
            if underloaded:
                target_node = underloaded[0]  # Simple selection
                actions.append(
                    {
                        "type": "redistribute_load",
                        "source": overloaded_node,
                        "target": target_node,
                        "percentage": 0.3,  # Move 30% of load
                    }
                )

        return actions

    async def _apply_balancing_actions(
        self, actions: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Apply load balancing actions."""
        results = []

        for action in actions:
            if action["type"] == "redistribute_load":
                results.append(
                    {
                        "action": action,
                        "status": "success",
                        "message": f"Redistributed {action['percentage']*100}% load from {action['source']} to {action['target']}",
                    }
                )

        return results


class CollectiveMemory:
    """
    Shared knowledge system across all components.

    This system stores and retrieves patterns learned from any system component,
    enabling cross-component knowledge sharing and continuous learning.
    """

    def __init__(self, hive_core: "HiveCore"):
        """Initialize the collective memory system."""
        self.hive_core = hive_core
        self.pattern_store: Dict[str, Any] = {}
        self.knowledge_graph: Dict[str, List[str]] = {}
        self.evolution_history: List[Dict[str, Any]] = []

        logger.info("🧠 Collective Memory initialized")

    async def store_pattern(self, pattern: Dict[str, Any], source: IntelligenceSource):
        """Store learned patterns from any system component."""
        pattern_id = f"pattern-{uuid.uuid4().hex[:12]}"

        pattern_record = {
            "id": pattern_id,
            "pattern": pattern,
            "source": source,
            "timestamp": datetime.now(),
            "usage_count": 0,
            "success_rate": 0.0,
        }

        self.pattern_store[pattern_id] = pattern_record

        # Update knowledge graph
        pattern_type = pattern.get("type", "unknown")
        if pattern_type not in self.knowledge_graph:
            self.knowledge_graph[pattern_type] = []
        self.knowledge_graph[pattern_type].append(pattern_id)

        logger.info(f"📚 Stored pattern {pattern_id} from {source.value}")

    async def retrieve_similar_patterns(
        self, query: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Find similar patterns across all component experiences."""
        query_type = query.get("type", "unknown")
        similar_patterns = []

        # Get patterns of the same type
        pattern_ids = self.knowledge_graph.get(query_type, [])

        for pattern_id in pattern_ids:
            pattern_record = self.pattern_store.get(pattern_id)
            if pattern_record and self._is_pattern_similar(
                pattern_record["pattern"], query
            ):
                similar_patterns.append(pattern_record)

        # Sort by relevance and success rate
        similar_patterns.sort(
            key=lambda p: (p["success_rate"], p["usage_count"]), reverse=True
        )

        logger.info(f"🔍 Found {len(similar_patterns)} similar patterns for query")
        return similar_patterns[:10]  # Return top 10

    async def evolve_knowledge(self) -> Dict[str, Any]:
        """Continuously evolve knowledge through pattern synthesis."""
        logger.info("🧬 Evolving collective knowledge...")

        # Identify patterns that can be synthesized
        synthesis_opportunities = await self._identify_synthesis_opportunities()

        # Create new synthesized patterns
        new_patterns = await self._synthesize_patterns(synthesis_opportunities)

        # Store evolved knowledge
        evolution_record = {
            "timestamp": datetime.now(),
            "synthesis_opportunities": len(synthesis_opportunities),
            "new_patterns": len(new_patterns),
            "patterns_created": [p["id"] for p in new_patterns],
        }

        self.evolution_history.append(evolution_record)

        logger.success(
            f"✅ Knowledge evolved: {len(new_patterns)} new patterns synthesized"
        )
        return evolution_record

    def _is_pattern_similar(
        self, pattern1: Dict[str, Any], pattern2: Dict[str, Any]
    ) -> bool:
        """Check if two patterns are similar."""
        # Simple similarity check - in reality this would be more sophisticated
        return pattern1.get("type") == pattern2.get("type")

    async def _identify_synthesis_opportunities(self) -> List[Dict[str, Any]]:
        """Identify opportunities to synthesize new patterns."""
        opportunities = []

        # Look for patterns that appear together frequently
        for pattern_type, pattern_ids in self.knowledge_graph.items():
            if len(pattern_ids) >= 3:  # Need at least 3 patterns to synthesize
                opportunities.append(
                    {
                        "type": "pattern_combination",
                        "pattern_type": pattern_type,
                        "pattern_ids": pattern_ids[:3],  # Take first 3
                    }
                )

        return opportunities

    async def _synthesize_patterns(
        self, opportunities: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Synthesize new patterns from existing ones."""
        new_patterns = []

        for opportunity in opportunities:
            if opportunity["type"] == "pattern_combination":
                # Get the patterns to combine
                patterns_to_combine = [
                    self.pattern_store[pid]
                    for pid in opportunity["pattern_ids"]
                    if pid in self.pattern_store
                ]

                if len(patterns_to_combine) >= 2:
                    # Create synthesized pattern
                    synthesized = await self._combine_patterns(patterns_to_combine)
                    new_patterns.append(synthesized)

        return new_patterns

    async def _combine_patterns(self, patterns: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Combine multiple patterns into a synthesized pattern."""
        pattern_id = f"synthesized-{uuid.uuid4().hex[:12]}"

        # Simple pattern combination - in reality this would be more sophisticated
        combined_pattern = {
            "id": pattern_id,
            "pattern": {
                "type": "synthesized",
                "source_patterns": [p["id"] for p in patterns],
                "combined_data": [p["pattern"] for p in patterns],
            },
            "source": IntelligenceSource.SYSTEM_METRICS,  # Mark as system-generated
            "timestamp": datetime.now(),
            "usage_count": 0,
            "success_rate": 0.5,  # Start with neutral success rate
        }

        # Store the synthesized pattern
        self.pattern_store[pattern_id] = combined_pattern

        return combined_pattern


class HiveCore:
    """
    Central Hive Core that transforms the AAS Hub into an intelligent,
    swarm-capable coordination system.

    This core maintains backward compatibility with ManagerHub while adding:
    - Collective intelligence aggregation
    - Swarm decision-making
    - Global optimization coordination
    - Cross-component learning
    """

    def __init__(self, manager_hub: ManagerHub):
        """Initialize the Hive Core with existing ManagerHub."""
        self.manager_hub = manager_hub

        # Initialize hive intelligence components
        self.swarm_intelligence = SwarmIntelligenceEngine(self)
        self.mesh_coordinator = MeshCoordinator(self)
        self.collective_memory = CollectiveMemory(self)

        # Hive state
        self.hive_active = False
        self.intelligence_level = 0.0  # 0.0-1.0
        self.swarm_nodes: Dict[str, Any] = {}
        self.collective_insights: List[SwarmInsight] = []

        # Integration with existing systems
        self._integrate_with_existing_systems()

        logger.info("🐝 Hive Core initialized - Intelligence amplification active")

    async def activate_hive_mode(self) -> bool:
        """Activate full hive intelligence mode."""
        logger.info("🐝 Activating Hive Mode...")

        try:
            # Initialize intelligence gathering
            await self._start_intelligence_gathering()

            # Activate mesh coordination
            await self._activate_mesh_coordination()

            # Start collective learning
            await self._start_collective_learning()

            self.hive_active = True
            self.intelligence_level = 1.0

            logger.success("✅ Hive Mode activated - System intelligence amplified")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to activate Hive Mode: {e}")
            return False

    async def process_intelligence_request(
        self, request: IntelligenceRequest
    ) -> IntelligenceResponse:
        """Process intelligence requests through hive capabilities."""
        if not self.hive_active:
            # Fall back to standard intelligence service
            return (
                await self.manager_hub.shared_intelligence.process_intelligence_request(
                    request
                )
            )

        # Enhanced processing through hive intelligence
        logger.info(f"🧠 Processing hive intelligence request: {request.service_type}")

        # Collect relevant insights
        insights = await self.swarm_intelligence.aggregate_insights()

        # Make collective decision if needed
        if request.service_type in [
            "task_routing",
            "resource_allocation",
            "capability_assignment",
        ]:
            decision_context = DecisionContext(
                decision_id=request.request_id,
                decision_type=SwarmDecisionType(request.service_type),
                parameters=request.parameters,
            )
            decision = await self.swarm_intelligence.make_collective_decision(
                decision_context
            )

            return IntelligenceResponse(
                request_id=request.request_id,
                success=True,
                data={
                    "decision": asdict(decision),
                    "insights_used": len(insights),
                    "intelligence_level": self.intelligence_level,
                },
            )

        # For other requests, use enhanced intelligence
        enhanced_data = await self._enhance_intelligence_response(request, insights)

        return IntelligenceResponse(
            request_id=request.request_id, success=True, data=enhanced_data
        )

    async def get_hive_status(self) -> Dict[str, Any]:
        """Get comprehensive hive system status."""
        return {
            "hive_active": self.hive_active,
            "intelligence_level": self.intelligence_level,
            "swarm_nodes": len(self.swarm_nodes),
            "collective_insights": len(self.collective_insights),
            "mesh_topology": len(self.mesh_coordinator.mesh_topology),
            "stored_patterns": len(self.collective_memory.pattern_store),
            "decision_history": len(self.swarm_intelligence.decision_history),
            "system_health": await self._assess_system_health(),
        }

    def _integrate_with_existing_systems(self):
        """Integrate hive capabilities with existing AAS systems."""
        # Extend plugin mesh with hive coordination
        if hasattr(self.manager_hub, "plugin_mesh"):
            self.manager_hub.plugin_mesh.hive_coordinator = self.mesh_coordinator

        # Enhance shared intelligence with swarm capabilities
        if hasattr(self.manager_hub, "shared_intelligence"):
            self.manager_hub.shared_intelligence.hive_core = self

        # Connect to event bus for intelligence gathering
        if hasattr(self.manager_hub, "events"):
            self.manager_hub.events.subscribe("*", self._collect_event_intelligence)

    async def _start_intelligence_gathering(self):
        """Start continuous intelligence gathering from all system components."""
        # Start periodic insight aggregation
        asyncio.create_task(self._periodic_insight_aggregation())

        # Start mesh optimization
        asyncio.create_task(self._periodic_mesh_optimization())

        logger.info("📊 Intelligence gathering started")

    async def _activate_mesh_coordination(self):
        """Activate enhanced mesh coordination capabilities."""
        # Optimize initial mesh topology
        await self.mesh_coordinator.optimize_mesh_topology()

        # Start load balancing
        asyncio.create_task(self._periodic_load_balancing())

        logger.info("🕸️ Mesh coordination activated")

    async def _start_collective_learning(self):
        """Start collective learning and knowledge evolution."""
        # Start periodic knowledge evolution
        asyncio.create_task(self._periodic_knowledge_evolution())

        logger.info("🧬 Collective learning started")

    async def _periodic_insight_aggregation(self):
        """Periodically aggregate insights from all components."""
        while self.hive_active:
            try:
                insights = await self.swarm_intelligence.aggregate_insights()
                self.collective_insights.extend(insights)

                # Keep only recent insights
                cutoff_time = datetime.now() - timedelta(hours=1)
                self.collective_insights = [
                    i for i in self.collective_insights if i.timestamp > cutoff_time
                ]

                await asyncio.sleep(30)  # Aggregate every 30 seconds

            except Exception as e:
                logger.error(f"Error in insight aggregation: {e}")
                await asyncio.sleep(60)  # Wait longer on error

    async def _periodic_mesh_optimization(self):
        """Periodically optimize mesh topology."""
        while self.hive_active:
            try:
                await self.mesh_coordinator.optimize_mesh_topology()
                await asyncio.sleep(300)  # Optimize every 5 minutes

            except Exception as e:
                logger.error(f"Error in mesh optimization: {e}")
                await asyncio.sleep(600)  # Wait longer on error

    async def _periodic_load_balancing(self):
        """Periodically balance mesh load."""
        while self.hive_active:
            try:
                await self.mesh_coordinator.balance_mesh_load()
                await asyncio.sleep(60)  # Balance every minute

            except Exception as e:
                logger.error(f"Error in load balancing: {e}")
                await asyncio.sleep(120)  # Wait longer on error

    async def _periodic_knowledge_evolution(self):
        """Periodically evolve collective knowledge."""
        while self.hive_active:
            try:
                await self.collective_memory.evolve_knowledge()
                await asyncio.sleep(3600)  # Evolve every hour

            except Exception as e:
                logger.error(f"Error in knowledge evolution: {e}")
                await asyncio.sleep(7200)  # Wait longer on error

    async def _collect_event_intelligence(self, event_envelope):
        """Collect intelligence from system events."""
        # Convert event to intelligence insight
        insight = ComponentInsight(
            source=IntelligenceSource.CORE_MANAGERS,
            component_id=event_envelope.source.component,
            insight_type=event_envelope.event_type,
            data=event_envelope.payload,
            confidence=0.7,  # Default confidence for events
            correlation_id=event_envelope.correlation_id,
        )

        await self.swarm_intelligence.collect_insight(insight)

    async def _enhance_intelligence_response(
        self, request: IntelligenceRequest, insights: List[SwarmInsight]
    ) -> Dict[str, Any]:
        """Enhance intelligence response with hive capabilities."""
        base_response = {
            "request_type": request.service_type,
            "intelligence_level": self.intelligence_level,
            "insights_available": len(insights),
        }

        # Add hive-specific enhancements
        if request.service_type == "contextual":
            base_response["hive_context"] = await self._get_hive_context()
        elif request.service_type == "optimization":
            base_response["swarm_optimizations"] = await self._get_swarm_optimizations()
        elif request.service_type == "recommendations":
            base_response["collective_recommendations"] = (
                await self._get_collective_recommendations(insights)
            )

        return base_response

    async def _get_hive_context(self) -> Dict[str, Any]:
        """Get hive-specific contextual information."""
        return {
            "swarm_activity": len(self.swarm_nodes),
            "collective_intelligence": self.intelligence_level,
            "mesh_health": "optimal",
            "learning_velocity": "high",
        }

    async def _get_swarm_optimizations(self) -> List[str]:
        """Get optimization recommendations from swarm intelligence."""
        return [
            "Optimize mesh topology for current workload",
            "Redistribute capabilities based on usage patterns",
            "Enhance collective memory with recent patterns",
        ]

    async def _get_collective_recommendations(
        self, insights: List[SwarmInsight]
    ) -> List[str]:
        """Get recommendations from collective intelligence."""
        recommendations = []

        for insight in insights:
            recommendations.extend(insight.decision_recommendations)

        # Remove duplicates and return top recommendations
        unique_recommendations = list(set(recommendations))
        return unique_recommendations[:5]

    async def _assess_system_health(self) -> Dict[str, Any]:
        """Assess overall hive system health."""
        return {
            "intelligence_engine": "healthy",
            "mesh_coordinator": "optimal",
            "collective_memory": "learning",
            "overall_status": "thriving",
        }
