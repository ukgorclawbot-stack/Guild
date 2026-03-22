"""
AAS Hive Evolution - Transforming the Hub into a Distributed Intelligence Hive

This module evolves the existing AAS architecture into a true Hive-style core with:
1. Collective intelligence aggregation from all system components
2. Distributed mesh networks extending to Merlin Swarm
3. Swarm decision-making with cross-system consensus
4. Adaptive topology optimization for maximum efficiency
5. Unified knowledge sharing across plugins, agents, and core systems

The evolution maintains full backward compatibility while adding transformative capabilities.
"""

import asyncio
import uuid
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass, field, asdict
from enum import Enum
from loguru import logger

from core.hive_core import (
    HiveCore,
    ComponentInsight,
    DecisionContext,
    SwarmDecisionType,
)
from core.merlin_swarm import AgentCollective
from core.mesh_network import MeshNetwork
from core.shared_intelligence_service import (
    IntelligenceRequest,
)
from core.managers import ManagerHub


class HiveNodeType(Enum):
    """Types of nodes in the Hive network."""

    CORE_HUB = "core_hub"  # Central Hive Core
    PLUGIN_NODE = "plugin_node"  # Individual plugin
    MERLIN_AGENT = "merlin_agent"  # Merlin agent
    CHIMERA_SYNTHESIS = "chimera_synthesis"  # Chimera plugin combination
    EXTERNAL_SYSTEM = "external_system"  # External integration
    EDGE_GATEWAY = "edge_gateway"  # Edge computing gateway


class HiveIntelligenceLevel(Enum):
    """Levels of intelligence in the Hive system."""

    REACTIVE = "reactive"  # Responds to events
    ADAPTIVE = "adaptive"  # Learns and adapts
    PREDICTIVE = "predictive"  # Predicts and prepares
    AUTONOMOUS = "autonomous"  # Self-managing
    COLLECTIVE = "collective"  # Swarm intelligence
    TRANSCENDENT = "transcendent"  # Beyond individual capabilities


class HiveDecisionScope(Enum):
    """Scope of decisions in the Hive system."""

    LOCAL = "local"  # Single node decision
    CLUSTER = "cluster"  # Group of related nodes
    DOMAIN = "domain"  # Specific capability domain
    SYSTEM = "system"  # Entire AAS system
    ECOSYSTEM = "ecosystem"  # AAS + external systems
    UNIVERSAL = "universal"  # Cross-system optimization


@dataclass
class HiveNode:
    """Represents a node in the Hive network."""

    node_id: str
    node_type: HiveNodeType
    intelligence_level: HiveIntelligenceLevel
    capabilities: List[str]
    current_load: float = 0.0  # 0.0-1.0
    performance_score: float = 0.8  # 0.0-1.0
    trust_level: float = 0.8  # 0.0-1.0
    connections: Set[str] = field(default_factory=set)
    last_heartbeat: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HiveCluster:
    """Represents a cluster of related nodes."""

    cluster_id: str
    cluster_type: str
    member_nodes: Set[str]
    cluster_capabilities: List[str]
    coordination_strategy: str
    performance_metrics: Dict[str, float] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class CollectiveDecision:
    """Decision made by the collective Hive intelligence."""

    decision_id: str
    scope: HiveDecisionScope
    decision_type: str
    context: Dict[str, Any]
    participating_nodes: Set[str]
    consensus_mechanism: str
    chosen_action: Dict[str, Any]
    confidence_score: float
    expected_outcomes: List[str]
    fallback_actions: List[Dict[str, Any]] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class HiveKnowledge:
    """Knowledge entry in the collective Hive memory."""

    knowledge_id: str
    knowledge_type: str  # "pattern", "solution", "optimization", "prediction"
    content: Dict[str, Any]
    source_nodes: Set[str]
    validation_score: float  # 0.0-1.0
    usage_frequency: int = 0
    success_rate: float = 0.5
    tags: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    last_used: datetime = field(default_factory=datetime.now)


class HiveTopologyOptimizer:
    """
    Optimizes the Hive network topology for maximum efficiency.

    This optimizer continuously analyzes communication patterns, load distribution,
    and performance metrics to adapt the network topology dynamically.
    """

    def __init__(self, hive_core: "DistributedHiveCore"):
        """Initialize the topology optimizer."""
        self.hive_core = hive_core
        self.optimization_history: List[Dict[str, Any]] = []
        self.topology_metrics: Dict[str, float] = {}

        # Optimization parameters
        self.optimization_interval = timedelta(minutes=5)
        self.load_threshold = 0.8
        self.latency_threshold = 100.0  # milliseconds
        self.efficiency_target = 0.9

        logger.info("🔧 Hive Topology Optimizer initialized")

    async def optimize_topology(self) -> Dict[str, Any]:
        """Optimize the Hive network topology based on current metrics."""
        logger.info("🔧 Starting Hive topology optimization...")

        # Analyze current topology
        current_metrics = await self._analyze_current_topology()

        # Identify optimization opportunities
        opportunities = await self._identify_optimization_opportunities(current_metrics)

        # Generate optimization proposals
        proposals = await self._generate_optimization_proposals(opportunities)

        # Select best optimization strategy
        selected_strategy = await self._select_optimization_strategy(proposals)

        # Apply optimization
        if selected_strategy:
            result = await self._apply_optimization(selected_strategy)
            logger.success(
                f"✅ Topology optimization applied: {selected_strategy['type']}"
            )
            return result
        else:
            logger.info("ℹ️ No optimization needed - topology is already optimal")
            return {"status": "optimal", "metrics": current_metrics}

    async def _analyze_current_topology(self) -> Dict[str, Any]:
        """Analyze the current network topology and performance."""
        nodes = self.hive_core.nodes
        clusters = self.hive_core.clusters

        # Calculate topology metrics
        metrics = {
            "total_nodes": len(nodes),
            "total_clusters": len(clusters),
            "avg_node_load": (
                sum(n.current_load for n in nodes.values()) / len(nodes) if nodes else 0
            ),
            "avg_performance": (
                sum(n.performance_score for n in nodes.values()) / len(nodes)
                if nodes
                else 0
            ),
            "connectivity_ratio": self._calculate_connectivity_ratio(),
            "load_distribution": self._calculate_load_distribution(),
            "bottleneck_nodes": self._identify_bottleneck_nodes(),
            "underutilized_nodes": self._identify_underutilized_nodes(),
        }

        return metrics

    async def _identify_optimization_opportunities(
        self, metrics: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Identify opportunities for topology optimization."""
        opportunities = []

        # High load nodes need load balancing
        if metrics["avg_node_load"] > self.load_threshold:
            opportunities.append(
                {
                    "type": "load_balancing",
                    "priority": 0.9,
                    "description": "High average node load detected",
                    "affected_nodes": metrics["bottleneck_nodes"],
                }
            )

        # Poor connectivity needs mesh enhancement
        if metrics["connectivity_ratio"] < 0.6:
            opportunities.append(
                {
                    "type": "connectivity_enhancement",
                    "priority": 0.7,
                    "description": "Low connectivity ratio detected",
                    "target_ratio": 0.8,
                }
            )

        # Underutilized nodes can be better integrated
        if metrics["underutilized_nodes"]:
            opportunities.append(
                {
                    "type": "resource_integration",
                    "priority": 0.6,
                    "description": "Underutilized nodes detected",
                    "affected_nodes": metrics["underutilized_nodes"],
                }
            )

        return opportunities

    async def _generate_optimization_proposals(
        self, opportunities: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Generate concrete proposals for topology optimization."""
        proposals = []
        for opp in opportunities:
            if opp["type"] == "load_balancing":
                proposals.append({
                    "type": "rebalance_clusters",
                    "priority": opp["priority"],
                    "description": opp["description"],
                    "affected_nodes": opp["affected_nodes"],
                    "action": "distribute_load"
                })
            elif opp["type"] == "connectivity_enhancement":
                proposals.append({
                    "type": "create_mesh_links",
                    "priority": opp["priority"],
                    "description": opp["description"],
                    "target_ratio": opp.get("target_ratio", 0.8),
                    "action": "add_connections"
                })
            elif opp["type"] == "resource_integration":
                proposals.append({
                    "type": "promote_underutilized",
                    "priority": opp["priority"],
                    "description": opp["description"],
                    "affected_nodes": opp["affected_nodes"],
                    "action": "increase_priority"
                })
        return proposals

    async def _select_optimization_strategy(
        self, proposals: List[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        """Select the best optimization strategy from proposals."""
        if not proposals:
            return None
        # Simply pick the highest priority proposal for now
        return max(proposals, key=lambda x: x["priority"])

    async def _apply_optimization(self, strategy: Dict[str, Any]) -> Dict[str, Any]:
        """Apply the selected optimization strategy to the network."""
        # Record the optimization
        self.optimization_history.append({
            "timestamp": datetime.now(),
            "strategy": strategy,
            "status": "applied"
        })
        
        # Implementation of actual optimization logic would go here
        # For now, we just acknowledge the application
        return {"status": "success", "applied_strategy": strategy["type"]}

    def _calculate_connectivity_ratio(self) -> float:
        """Calculate the connectivity ratio of the network."""
        if not self.hive_core.nodes:
            return 0.0

        total_possible_connections = len(self.hive_core.nodes) * (
            len(self.hive_core.nodes) - 1
        )
        if total_possible_connections == 0:
            return 1.0

        actual_connections = sum(
            len(node.connections) for node in self.hive_core.nodes.values()
        )
        return actual_connections / total_possible_connections

    def _calculate_load_distribution(self) -> Dict[str, float]:
        """Calculate load distribution statistics."""
        if not self.hive_core.nodes:
            return {}

        loads = [node.current_load for node in self.hive_core.nodes.values()]
        return {
            "min": min(loads),
            "max": max(loads),
            "avg": sum(loads) / len(loads),
            "std_dev": (
                sum((x - sum(loads) / len(loads)) ** 2 for x in loads) / len(loads)
            )
            ** 0.5,
        }

    def _identify_bottleneck_nodes(self) -> List[str]:
        """Identify nodes that are bottlenecks in the system."""
        bottlenecks = []
        for node_id, node in self.hive_core.nodes.items():
            if node.current_load > self.load_threshold:
                bottlenecks.append(node_id)
        return bottlenecks

    def _identify_underutilized_nodes(self) -> List[str]:
        """Identify nodes that are underutilized."""
        underutilized = []
        for node_id, node in self.hive_core.nodes.items():
            if node.current_load < 0.2 and node.performance_score > 0.7:
                underutilized.append(node_id)
        return underutilized


class CollectiveIntelligenceEngine:
    """
    Advanced collective intelligence engine that aggregates insights from
    all Hive nodes to make system-wide optimization decisions.
    """

    def __init__(self, hive_core: "DistributedHiveCore"):
        """Initialize the collective intelligence engine."""
        self.hive_core = hive_core
        self.collective_memory: Dict[str, HiveKnowledge] = {}
        self.decision_patterns: Dict[str, Any] = {}
        self.prediction_models: Dict[str, Any] = {}

        # Intelligence parameters
        self.consensus_threshold = 0.7
        self.confidence_threshold = 0.8
        self.learning_rate = 0.1
        self.memory_retention = timedelta(days=30)

        logger.info("🧠 Collective Intelligence Engine initialized")

    async def make_collective_decision(
        self,
        decision_context: DecisionContext,
        participating_nodes: Optional[Set[str]] = None,
    ) -> CollectiveDecision:
        """
        Make a collective decision using input from multiple Hive nodes.

        Args:
            decision_context: Context for the decision
            participating_nodes: Specific nodes to include (None for all relevant)

        Returns:
            Collective decision with consensus information
        """
        logger.info(f"🧠 Making collective decision: {decision_context.decision_type}")

        # Determine participating nodes
        if participating_nodes is None:
            participating_nodes = await self._select_relevant_nodes(decision_context)

        # Gather insights from participating nodes
        insights = await self._gather_node_insights(
            decision_context, participating_nodes
        )

        # Generate decision proposals
        proposals = await self._generate_decision_proposals(decision_context, insights)

        # Evaluate proposals using collective intelligence
        evaluation = await self._evaluate_proposals(proposals, insights)

        # Reach consensus on best proposal
        consensus = await self._reach_consensus(evaluation, participating_nodes)

        # Create collective decision
        decision = CollectiveDecision(
            decision_id=str(uuid.uuid4()),
            scope=self._determine_decision_scope(decision_context),
            decision_type=decision_context.decision_type.value,
            context=decision_context.parameters,
            participating_nodes=participating_nodes,
            consensus_mechanism=consensus["mechanism"],
            chosen_action=consensus["chosen_action"],
            confidence_score=consensus["confidence"],
            expected_outcomes=consensus["expected_outcomes"],
            fallback_actions=consensus.get("fallback_actions", []),
        )

        # Learn from decision
        await self._learn_from_decision(decision, insights)

        logger.success(
            f"✅ Collective decision made with {consensus['confidence']:.2f} confidence"
        )
        return decision

    async def _select_relevant_nodes(self, context: DecisionContext) -> Set[str]:
        """Select nodes relevant to the decision context."""
        relevant_nodes = set()

        # Include nodes with relevant capabilities
        for node_id, node in self.hive_core.nodes.items():
            if any(
                cap in context.parameters.get("required_capabilities", [])
                for cap in node.capabilities
            ):
                relevant_nodes.add(node_id)

        # Include high-performance nodes for critical decisions
        if context.priority > 0.8:
            high_performers = sorted(
                self.hive_core.nodes.items(),
                key=lambda x: x[1].performance_score,
                reverse=True,
            )[:5]  # Top 5 performers
            relevant_nodes.update(node_id for node_id, _ in high_performers)

        # Ensure minimum participation
        if len(relevant_nodes) < 3:
            all_nodes = list(self.hive_core.nodes.keys())
            relevant_nodes.update(all_nodes[: max(3, len(all_nodes))])

        return relevant_nodes

    async def _gather_node_insights(
        self, context: DecisionContext, nodes: Set[str]
    ) -> Dict[str, ComponentInsight]:
        """Gather insights from participating nodes."""
        insights = {}

        for node_id in nodes:
            try:
                # Request insight from node
                insight_request = IntelligenceRequest(
                    request_id=str(uuid.uuid4()),
                    component=f"hive_node:{node_id}",
                    service_type="decision_insight",
                    parameters={
                        "decision_context": asdict(context),
                        "node_perspective": True,
                    },
                )

                # Get insight (this would be implemented by each node type)
                insight = await self._request_node_insight(node_id, insight_request)
                if insight:
                    insights[node_id] = insight

            except Exception as e:
                logger.warning(f"Failed to get insight from node {node_id}: {e}")

        return insights

    async def learn_pattern(self, pattern_data: Dict[str, Any]) -> str:
        """Learn a new pattern from system behavior."""
        pattern_id = str(uuid.uuid4())

        knowledge = HiveKnowledge(
            knowledge_id=pattern_id,
            knowledge_type="pattern",
            content=pattern_data,
            source_nodes=set(pattern_data.get("source_nodes", [])),
            validation_score=pattern_data.get("confidence", 0.5),
            tags=pattern_data.get("tags", []),
        )

        self.collective_memory[pattern_id] = knowledge

        logger.info(f"📚 Learned new pattern: {pattern_id}")
        return pattern_id

    async def predict_outcome(self, scenario: Dict[str, Any]) -> Dict[str, Any]:
        """Predict outcomes based on collective knowledge."""
        # Find similar patterns in collective memory
        similar_patterns = await self._find_similar_patterns(scenario)

        # Aggregate predictions from similar patterns
        predictions = []
        for pattern in similar_patterns:
            if "outcomes" in pattern.content:
                predictions.append(
                    {
                        "prediction": pattern.content["outcomes"],
                        "confidence": pattern.validation_score,
                        "source_pattern": pattern.knowledge_id,
                    }
                )

        # Combine predictions
        if predictions:
            combined_prediction = await self._combine_predictions(predictions)
            logger.info(
                f"🔮 Generated prediction with {combined_prediction['confidence']:.2f} confidence"
            )
            return combined_prediction
        else:
            logger.warning("⚠️ No similar patterns found for prediction")
            return {"prediction": "unknown", "confidence": 0.0}


class DistributedHiveCore(HiveCore):
    """
    Distributed Hive Core that extends the existing HiveCore with
    advanced collective intelligence and mesh network capabilities.

    This evolution maintains full backward compatibility while adding:
    - Distributed mesh networks extending to Merlin Swarm
    - Collective decision-making across all system components
    - Adaptive topology optimization
    - Cross-system knowledge sharing and learning
    """

    def __init__(self, hub: ManagerHub):
        """Initialize the Distributed Hive Core."""
        super().__init__(hub)

        # Distributed components
        self.nodes: Dict[str, HiveNode] = {}
        self.clusters: Dict[str, HiveCluster] = {}
        self.topology_optimizer = HiveTopologyOptimizer(self)
        self.collective_intelligence = CollectiveIntelligenceEngine(self)

        # Network components
        self.node_id = "core_hub"
        self.mesh_network = MeshNetwork(self.node_id, self)
        self.merlin_swarm = AgentCollective(self)

        # Integration with existing systems
        self.plugin_mesh = hub.plugin_mesh
        self.shared_intelligence = hub.shared_intelligence

        # Hive configuration
        self.intelligence_level = HiveIntelligenceLevel.COLLECTIVE
        self.auto_optimization = True
        self.cross_system_learning = True

        logger.info("🏗️ Distributed Hive Core initialized")

    async def _announce_node_to_network(self, node: HiveNode):
        """Announce a node's presence to the mesh network."""
        try:
            from core.mesh_network import MeshMessage, MeshProtocolMessage
            
            announcement = {
                "node_id": node.node_id,
                "node_type": node.node_type.value,
                "intelligence_level": node.intelligence_level.value,
                "capabilities": node.capabilities,
                "timestamp": datetime.now().isoformat(),
            }

            await self.mesh_network.broadcast_message(
                MeshMessage(
                    message_id=f"announce-{uuid.uuid4().hex[:8]}",
                    message_type=MeshProtocolMessage.CAPABILITY_ANNOUNCEMENT,
                    sender_id=self.node_id,
                    recipient_id=None,
                    payload=announcement,
                )
            )
            logger.debug(f"📢 Announced node {node.node_id} to network")
        except Exception as e:
            logger.warning(f"⚠️ Failed to announce node {node.node_id}: {e}")

    async def _update_network_topology(self):
        """Update the global network topology based on current nodes."""
        try:
            await self.topology_optimizer.optimize_topology()
        except Exception as e:
            logger.warning(f"⚠️ Failed to update network topology: {e}")

    async def initialize_hive_network(self):
        """Initialize the distributed Hive network."""
        logger.info("🚀 Initializing Hive network...")

        # Register core hub as primary node
        await self.register_hive_node(
            node_id="core_hub",
            node_type=HiveNodeType.CORE_HUB,
            intelligence_level=HiveIntelligenceLevel.COLLECTIVE,
            capabilities=[
                "coordination",
                "optimization",
                "decision_making",
                "learning",
            ],
        )

        # Integrate existing plugin mesh
        await self._integrate_plugin_mesh()

        # Integrate Merlin swarm
        await self._integrate_merlin_swarm()

        # Start topology optimization
        if self.auto_optimization:
            asyncio.create_task(self._continuous_optimization())

        # Start collective learning
        if self.cross_system_learning:
            asyncio.create_task(self._continuous_learning())

        logger.success("✅ Hive network initialized successfully")

    async def register_hive_node(
        self,
        node_id: str,
        node_type: HiveNodeType,
        intelligence_level: HiveIntelligenceLevel,
        capabilities: List[str],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Register a new node in the Hive network."""
        try:
            node = HiveNode(
                node_id=node_id,
                node_type=node_type,
                intelligence_level=intelligence_level,
                capabilities=capabilities,
                metadata=metadata or {},
            )

            self.nodes[node_id] = node

            # Announce node to network
            await self._announce_node_to_network(node)

            # Update topology
            await self._update_network_topology()

            logger.success(f"✅ Registered Hive node: {node_id} ({node_type.value})")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to register Hive node {node_id}: {e}")
            return False

    def _resolve_node_type(self, value: Any) -> HiveNodeType:
        if isinstance(value, HiveNodeType):
            return value
        if not value:
            return HiveNodeType.EXTERNAL_SYSTEM
        key = str(value).strip().lower().replace("-", "_")
        mapping = {
            "core": HiveNodeType.CORE_HUB,
            "core_hub": HiveNodeType.CORE_HUB,
            "plugin": HiveNodeType.PLUGIN_NODE,
            "plugin_node": HiveNodeType.PLUGIN_NODE,
            "merlin": HiveNodeType.MERLIN_AGENT,
            "merlin_agent": HiveNodeType.MERLIN_AGENT,
            "chimera": HiveNodeType.CHIMERA_SYNTHESIS,
            "chimera_synthesis": HiveNodeType.CHIMERA_SYNTHESIS,
            "external": HiveNodeType.EXTERNAL_SYSTEM,
            "external_system": HiveNodeType.EXTERNAL_SYSTEM,
            "edge": HiveNodeType.EDGE_GATEWAY,
            "edge_gateway": HiveNodeType.EDGE_GATEWAY,
        }
        return mapping.get(key, HiveNodeType.EXTERNAL_SYSTEM)

    def _resolve_intelligence(self, value: Any) -> HiveIntelligenceLevel:
        if isinstance(value, HiveIntelligenceLevel):
            return value
        if not value:
            return HiveIntelligenceLevel.ADAPTIVE
        key = str(value).strip().lower()
        mapping = {
            "reactive": HiveIntelligenceLevel.REACTIVE,
            "adaptive": HiveIntelligenceLevel.ADAPTIVE,
            "predictive": HiveIntelligenceLevel.PREDICTIVE,
            "autonomous": HiveIntelligenceLevel.AUTONOMOUS,
            "collective": HiveIntelligenceLevel.COLLECTIVE,
            "transcendent": HiveIntelligenceLevel.TRANSCENDENT,
        }
        return mapping.get(key, HiveIntelligenceLevel.ADAPTIVE)

    def upsert_node_from_payload(
        self,
        node_id: str,
        node_type: Any,
        capabilities: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        intelligence_level: Any = None,
    ) -> HiveNode:
        if not node_id:
            raise ValueError("node_id required")
        node_type_value = self._resolve_node_type(node_type)
        intelligence_value = self._resolve_intelligence(intelligence_level)
        node = self.nodes.get(node_id)
        created = False
        if node is None:
            node = HiveNode(
                node_id=node_id,
                node_type=node_type_value,
                intelligence_level=intelligence_value,
                capabilities=list(capabilities or []),
                metadata=dict(metadata or {}),
            )
            self.nodes[node_id] = node
            created = True
        else:
            node.node_type = node_type_value
            node.intelligence_level = intelligence_value
            if capabilities is not None:
                node.capabilities = list(capabilities)
            if metadata:
                node.metadata.update(metadata)
        node.last_heartbeat = datetime.now()

        if created:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._announce_node_to_network(node))
                loop.create_task(self._update_network_topology())
            except RuntimeError:
                pass
        return node

    def heartbeat_node(
        self,
        node_id: str,
        metadata: Optional[Dict[str, Any]] = None,
        capabilities: Optional[List[str]] = None,
        node_type: Any = None,
    ) -> bool:
        if not node_id:
            return False
        node = self.nodes.get(node_id)
        if node is None:
            self.upsert_node_from_payload(
                node_id=node_id,
                node_type=node_type or HiveNodeType.EXTERNAL_SYSTEM,
                capabilities=capabilities or [],
                metadata=metadata or {},
            )
            return True
        if capabilities is not None:
            node.capabilities = list(capabilities)
        if metadata:
            node.metadata.update(metadata)
        node.last_heartbeat = datetime.now()
        return True

    def list_nodes(self, stale_after_sec: int = 120) -> List[Dict[str, Any]]:
        now = datetime.now()
        entries: List[Dict[str, Any]] = []
        for node in self.nodes.values():
            age_sec = (now - node.last_heartbeat).total_seconds()
            entries.append(
                {
                    "node_id": node.node_id,
                    "node_type": node.node_type.value,
                    "intelligence_level": node.intelligence_level.value,
                    "capabilities": node.capabilities,
                    "current_load": node.current_load,
                    "performance_score": node.performance_score,
                    "trust_level": node.trust_level,
                    "metadata": node.metadata,
                    "last_heartbeat": node.last_heartbeat.isoformat(),
                    "age_sec": age_sec,
                    "status": "online" if age_sec <= stale_after_sec else "stale",
                }
            )
        entries.sort(key=lambda item: item.get("last_heartbeat") or "", reverse=True)
        return entries

    async def create_hive_cluster(
        self,
        cluster_id: str,
        cluster_type: str,
        member_nodes: Set[str],
        coordination_strategy: str = "consensus",
    ) -> bool:
        """Create a cluster of related Hive nodes."""
        try:
            # Validate member nodes exist
            invalid_nodes = member_nodes - set(self.nodes.keys())
            if invalid_nodes:
                raise ValueError(f"Invalid nodes: {invalid_nodes}")

            # Aggregate capabilities from member nodes
            cluster_capabilities = []
            for node_id in member_nodes:
                cluster_capabilities.extend(self.nodes[node_id].capabilities)
            cluster_capabilities = list(set(cluster_capabilities))  # Remove duplicates

            cluster = HiveCluster(
                cluster_id=cluster_id,
                cluster_type=cluster_type,
                member_nodes=member_nodes,
                cluster_capabilities=cluster_capabilities,
                coordination_strategy=coordination_strategy,
            )

            self.clusters[cluster_id] = cluster

            logger.success(
                f"✅ Created Hive cluster: {cluster_id} with {len(member_nodes)} nodes"
            )
            return True

        except Exception as e:
            logger.error(f"❌ Failed to create Hive cluster {cluster_id}: {e}")
            return False

    async def execute_collective_task(
        self,
        task_description: str,
        required_capabilities: List[str],
        priority: float = 0.5,
        deadline: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Execute a task using collective Hive intelligence."""
        logger.info(f"🎯 Executing collective task: {task_description}")

        # Create decision context
        context = DecisionContext(
            decision_id=str(uuid.uuid4()),
            decision_type=SwarmDecisionType.TASK_ROUTING,
            parameters={
                "task_description": task_description,
                "required_capabilities": required_capabilities,
                "priority": priority,
                "deadline": deadline.isoformat() if deadline else None,
            },
            priority=priority,
            deadline=deadline,
        )

        # Make collective decision on task execution
        decision = await self.collective_intelligence.make_collective_decision(context)

        # Execute the chosen action
        result = await self._execute_collective_action(decision)

        logger.success(f"✅ Collective task completed: {task_description}")
        return result

    async def _integrate_plugin_mesh(self):
        """Integrate existing plugin mesh into Hive network."""
        if not self.plugin_mesh:
            return

        # Register each plugin as a Hive node
        for plugin_name, plugin_node in self.plugin_mesh.nodes.items():
            await self.register_hive_node(
                node_id=f"plugin:{plugin_name}",
                node_type=HiveNodeType.PLUGIN_NODE,
                intelligence_level=HiveIntelligenceLevel.ADAPTIVE,
                capabilities=[cap.name for cap in plugin_node.capabilities],
                metadata={
                    "plugin_instance": plugin_node.instance,
                    "success_rate": plugin_node.success_rate,
                    "avg_response_time": plugin_node.avg_response_time.total_seconds(),
                },
            )

        logger.success(
            f"✅ Integrated {len(self.plugin_mesh.nodes)} plugins into Hive network"
        )

    async def _integrate_merlin_swarm(self):
        """Integrate Merlin swarm into Hive network."""
        # Register each Merlin agent as a Hive node
        for agent_id, agent_profile in self.merlin_swarm.agents.items():
            await self.register_hive_node(
                node_id=f"merlin:{agent_id}",
                node_type=HiveNodeType.MERLIN_AGENT,
                intelligence_level=HiveIntelligenceLevel.AUTONOMOUS,
                capabilities=agent_profile.capabilities,
                metadata={
                    "agent_profile": agent_profile,
                    "role": agent_profile.role.value,
                    "expertise_areas": agent_profile.expertise_areas,
                },
            )

        logger.success(
            f"✅ Integrated {len(self.merlin_swarm.agents)} Merlin agents into Hive network"
        )

    async def _continuous_optimization(self):
        """Continuously optimize the Hive network topology."""
        while True:
            try:
                await asyncio.sleep(
                    self.topology_optimizer.optimization_interval.total_seconds()
                )
                await self.topology_optimizer.optimize_topology()
            except Exception as e:
                logger.error(f"❌ Topology optimization error: {e}")

    async def _learn_from_recent_activity(self):
        """Learn from recent Hive activity and update collective intelligence."""
        # This is a placeholder for actual learning logic
        # In a real implementation, this would analyze message success rates,
        # performance metrics, and outcome reports to update HiveKnowledge.
        logger.debug("🧠 Hive collective learning cycle completed")

    async def _continuous_learning(self):
        """Continuously learn from system behavior and outcomes."""
        while True:
            try:
                await asyncio.sleep(60)  # Learn every minute
                await self._learn_from_recent_activity()
            except Exception as e:
                logger.error(f"❌ Continuous learning error: {e}")

    async def get_hive_status(self) -> Dict[str, Any]:
        """Get comprehensive status of the Hive network."""
        return {
            "hive_core": {
                "intelligence_level": self.intelligence_level.value,
                "auto_optimization": self.auto_optimization,
                "cross_system_learning": self.cross_system_learning,
            },
            "network": {
                "total_nodes": len(self.nodes),
                "total_clusters": len(self.clusters),
                "node_types": {
                    nt.value: sum(1 for n in self.nodes.values() if n.node_type == nt)
                    for nt in HiveNodeType
                },
                "intelligence_levels": {
                    il.value: sum(
                        1 for n in self.nodes.values() if n.intelligence_level == il
                    )
                    for il in HiveIntelligenceLevel
                },
            },
            "collective_intelligence": {
                "knowledge_entries": len(
                    self.collective_intelligence.collective_memory
                ),
                "decision_patterns": len(
                    self.collective_intelligence.decision_patterns
                ),
                "prediction_models": len(
                    self.collective_intelligence.prediction_models
                ),
            },
            "topology": await self.topology_optimizer._analyze_current_topology(),
            "timestamp": datetime.now().isoformat(),
        }


# Factory function for easy initialization
async def create_distributed_hive_core(hub: ManagerHub) -> DistributedHiveCore:
    """Create and initialize a Distributed Hive Core."""
    hive_core = DistributedHiveCore(hub)
    await hive_core.initialize_hive_network()
    return hive_core
