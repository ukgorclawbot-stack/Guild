"""
Unified Intelligence System

Consolidates SwarmIntelligenceEngine, CollectiveIntelligenceEngine, and FleetIntelligenceEngine
into a single, coherent intelligence system that provides:
- Multi-source insight aggregation
- Collective decision-making with consensus
- Predictive system behavior analysis
- Distributed node coordination
- Learning from outcomes

This replaces multiple overlapping "intelligence" implementations with one authoritative system.
"""

import asyncio
import uuid
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class IntelligenceSource(Enum):
    """Sources of intelligence in the system."""
    PLUGIN = "plugin"
    AGENT = "agent"
    CORE_MANAGER = "core_manager"
    EXTERNAL_SYSTEM = "external_system"
    USER_FEEDBACK = "user_feedback"
    METRICS = "metrics"
    HIVE_NODE = "hive_node"


class DecisionType(Enum):
    """Types of decisions the intelligence system can make."""
    TASK_ROUTING = "task_routing"
    RESOURCE_ALLOCATION = "resource_allocation"
    CAPABILITY_ASSIGNMENT = "capability_assignment"
    WORKFLOW_OPTIMIZATION = "workflow_optimization"
    SYSTEM_ADAPTATION = "system_adaptation"
    EMERGENCY_RESPONSE = "emergency_response"


@dataclass
class Insight:
    """Intelligence insight from any system component."""
    source: IntelligenceSource
    component_id: str
    insight_type: str
    data: Dict[str, Any]
    confidence: float  # 0.0-1.0
    timestamp: datetime = field(default_factory=datetime.now)
    correlation_id: Optional[str] = None


@dataclass
class AggregatedInsight:
    """Aggregated insight from multiple sources."""
    insight_id: str
    insight_type: str
    contributing_sources: List[IntelligenceSource]
    aggregated_data: Dict[str, Any]
    collective_confidence: float
    consensus_level: float  # 0.0-1.0
    timestamp: datetime = field(default_factory=datetime.now)
    recommendations: List[str] = field(default_factory=list)


@dataclass
class DecisionContext:
    """Context for making intelligent decisions."""
    decision_id: str
    decision_type: DecisionType
    parameters: Dict[str, Any]
    constraints: Dict[str, Any] = field(default_factory=dict)
    priority: float = 0.5  # 0.0-1.0
    deadline: Optional[datetime] = None
    required_capabilities: List[str] = field(default_factory=list)


@dataclass
class Decision:
    """Decision made by the intelligence system."""
    decision_id: str
    decision_type: DecisionType
    chosen_option: Dict[str, Any]
    alternative_options: List[Dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.0
    reasoning: List[str] = field(default_factory=list)
    expected_outcome: Dict[str, Any] = field(default_factory=dict)
    participating_components: Set[str] = field(default_factory=set)
    timestamp: datetime = field(default_factory=datetime.now)


class UnifiedIntelligence:
    """
    Unified intelligence system that consolidates all intelligence/swarm/collective
    capabilities into one coherent system.
    
    Best practices integrated:
    - Multi-source insight aggregation (from SwarmIntelligenceEngine)
    - Distributed node coordination (from CollectiveIntelligenceEngine)  
    - Consensus-based decision making (from both)
    - Predictive capabilities (from both)
    - Learning from outcomes (best practice)
    """

    def __init__(self, hub: Any):
        """Initialize the unified intelligence system."""
        self.hub = hub
        
        # Insight management
        self.insights_buffer: List[Insight] = []
        self.aggregated_insights: Dict[str, AggregatedInsight] = {}
        self.insight_buffer_size = 1000
        
        # Decision management
        self.decision_history: List[Decision] = []
        self.decision_outcomes: Dict[str, Dict[str, Any]] = {}
        
        # Learning and patterns
        self.learning_patterns: Dict[str, Any] = {}
        self.prediction_models: Dict[str, Any] = {}
        
        # Configuration
        self.confidence_threshold = 0.7
        self.consensus_threshold = 0.6
        self.aggregation_interval = timedelta(seconds=30)
        self.learning_rate = 0.1
        
        logger.info("🧠 Unified Intelligence System initialized")

    async def collect_insight(self, insight: Insight):
        """
        Collect intelligence insight from any system component.
        
        Args:
            insight: Intelligence insight from a component
        """
        self.insights_buffer.append(insight)
        
        # Maintain buffer size
        if len(self.insights_buffer) > self.insight_buffer_size:
            self.insights_buffer = self.insights_buffer[-self.insight_buffer_size:]
        
        logger.debug(
            f"📊 Collected insight from {insight.source.value}:{insight.component_id}"
        )
        
        # Trigger immediate aggregation for high-confidence insights
        if insight.confidence > 0.9:
            await self._trigger_immediate_aggregation(insight)

    async def aggregate_insights(
        self, time_window: Optional[timedelta] = None
    ) -> List[AggregatedInsight]:
        """
        Aggregate insights from multiple sources into unified insights.
        
        Args:
            time_window: Time window for aggregation (default: 10 minutes)
            
        Returns:
            List of aggregated insights that meet confidence threshold
        """
        if not self.insights_buffer:
            return []
        
        # Filter insights by time window
        cutoff_time = datetime.now() - (time_window or timedelta(minutes=10))
        recent_insights = [i for i in self.insights_buffer if i.timestamp > cutoff_time]
        
        if not recent_insights:
            return []
        
        # Group insights by type and correlation
        insight_groups = self._group_insights(recent_insights)
        aggregated = []
        
        for group_key, insights in insight_groups.items():
            if len(insights) < 2:  # Need multiple sources for aggregation
                continue
            
            agg_insight = await self._create_aggregated_insight(group_key, insights)
            if agg_insight.collective_confidence > self.confidence_threshold:
                aggregated.append(agg_insight)
                self.aggregated_insights[agg_insight.insight_id] = agg_insight
        
        logger.info(
            f"🔄 Aggregated {len(aggregated)} insights from {len(recent_insights)} sources"
        )
        return aggregated

    async def make_decision(self, context: DecisionContext) -> Decision:
        """
        Make an intelligent decision using collective insights.
        
        Args:
            context: Decision context with parameters and constraints
            
        Returns:
            Decision with chosen option and reasoning
        """
        logger.info(f"🤔 Making decision: {context.decision_type.value}")
        
        # Gather relevant insights
        relevant_insights = await self._gather_relevant_insights(context)
        
        # Select participating components based on context
        participants = await self._select_participants(context, relevant_insights)
        
        # Generate decision options
        options = await self._generate_options(context, relevant_insights, participants)
        
        # Evaluate options using collective intelligence
        best_option = await self._evaluate_options(context, options, relevant_insights)
        
        # Create decision
        decision = Decision(
            decision_id=context.decision_id,
            decision_type=context.decision_type,
            chosen_option=best_option["option"],
            alternative_options=[opt["option"] for opt in options if opt != best_option],
            confidence=best_option["confidence"],
            reasoning=best_option["reasoning"],
            expected_outcome=best_option["expected_outcome"],
            participating_components=participants,
        )
        
        # Store for learning
        self.decision_history.append(decision)
        if len(self.decision_history) > 1000:
            self.decision_history = self.decision_history[-1000:]
        
        logger.success(
            f"✅ Decision made with {decision.confidence:.2f} confidence "
            f"({len(participants)} participants)"
        )
        return decision

    async def predict_outcome(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Predict system behavior based on collective experience and patterns.
        
        Args:
            context: Context for prediction
            
        Returns:
            Predictions with confidence scores
        """
        # Analyze historical patterns
        similar_contexts = self._find_similar_contexts(context)
        patterns = self._extract_patterns(similar_contexts)
        
        # Generate predictions
        predictions = {
            "likely_outcomes": self._predict_outcomes(patterns, context),
            "resource_requirements": self._predict_resources(patterns, context),
            "potential_bottlenecks": self._predict_bottlenecks(patterns, context),
            "optimization_opportunities": self._predict_optimizations(patterns, context),
            "confidence": self._calculate_prediction_confidence(patterns),
        }
        
        logger.info(
            f"🔮 Predicted outcomes with {predictions['confidence']:.2f} confidence"
        )
        return predictions

    async def learn_from_outcome(
        self, decision_id: str, actual_outcome: Dict[str, Any]
    ):
        """
        Learn from decision outcomes to improve future decisions.
        
        Args:
            decision_id: ID of the decision
            actual_outcome: Actual outcome that occurred
        """
        # Find the decision
        decision = next(
            (d for d in self.decision_history if d.decision_id == decision_id), None
        )
        if not decision:
            logger.warning(f"Decision {decision_id} not found for learning")
            return
        
        # Store outcome
        self.decision_outcomes[decision_id] = {
            "decision": decision,
            "actual_outcome": actual_outcome,
            "timestamp": datetime.now(),
        }
        
        # Update learning patterns
        await self._update_learning_patterns(decision, actual_outcome)
        
        logger.info(f"📚 Learned from decision {decision_id}")

    def _group_insights(self, insights: List[Insight]) -> Dict[str, List[Insight]]:
        """Group insights by type and correlation."""
        groups = {}
        for insight in insights:
            key = insight.insight_type
            if insight.correlation_id:
                key = f"{key}:{insight.correlation_id}"
            if key not in groups:
                groups[key] = []
            groups[key].append(insight)
        return groups

    async def _create_aggregated_insight(
        self, group_key: str, insights: List[Insight]
    ) -> AggregatedInsight:
        """Create aggregated insight from multiple sources."""
        # Aggregate data
        aggregated_data = {}
        for insight in insights:
            for k, v in insight.data.items():
                if k not in aggregated_data:
                    aggregated_data[k] = []
                aggregated_data[k].append(v)
        
        # Calculate collective confidence (weighted average)
        total_weight = sum(i.confidence for i in insights)
        collective_confidence = total_weight / len(insights) if insights else 0.0
        
        # Calculate consensus (how much sources agree)
        consensus_level = self._calculate_consensus(insights)
        
        # Extract contributing sources
        sources = list(set(i.source for i in insights))
        
        return AggregatedInsight(
            insight_id=str(uuid.uuid4()),
            insight_type=group_key.split(":")[0],
            contributing_sources=sources,
            aggregated_data=aggregated_data,
            collective_confidence=collective_confidence,
            consensus_level=consensus_level,
        )

    def _calculate_consensus(self, insights: List[Insight]) -> float:
        """Calculate consensus level among insights."""
        if len(insights) < 2:
            return 1.0
        
        # Simple consensus: how similar are the confidence scores
        confidences = [i.confidence for i in insights]
        avg_confidence = sum(confidences) / len(confidences)
        variance = sum((c - avg_confidence) ** 2 for c in confidences) / len(confidences)
        
        # Lower variance = higher consensus
        consensus = 1.0 - min(variance, 1.0)
        return consensus

    async def _trigger_immediate_aggregation(self, insight: Insight):
        """Trigger immediate aggregation for high-confidence insights."""
        # Find related insights
        related = [
            i for i in self.insights_buffer
            if i.insight_type == insight.insight_type
            and i.correlation_id == insight.correlation_id
        ]
        
        if len(related) >= 2:
            agg = await self._create_aggregated_insight(
                insight.insight_type, related
            )
            self.aggregated_insights[agg.insight_id] = agg

    async def _gather_relevant_insights(
        self, context: DecisionContext
    ) -> List[Insight]:
        """Gather insights relevant to decision context."""
        relevant = []
        for insight in self.insights_buffer:
            # Check if insight is relevant to decision type
            if self._is_insight_relevant(insight, context):
                relevant.append(insight)
        return relevant

    def _is_insight_relevant(self, insight: Insight, context: DecisionContext) -> bool:
        """Check if insight is relevant to decision context."""
        # Simple relevance: check if insight type relates to decision type
        decision_keywords = context.decision_type.value.split("_")
        insight_keywords = insight.insight_type.split("_")
        return any(kw in insight_keywords for kw in decision_keywords)

    async def _select_participants(
        self, context: DecisionContext, insights: List[Insight]
    ) -> Set[str]:
        """Select components that should participate in decision."""
        participants = set()
        
        # Add components that provided relevant insights
        for insight in insights:
            if insight.confidence > 0.7:
                participants.add(insight.component_id)
        
        # Add components with required capabilities
        if context.required_capabilities and hasattr(self.hub, 'plugin_manager'):
            for cap in context.required_capabilities:
                providers = self.hub.plugin_manager.capabilities.get_providers(cap)
                participants.update(providers)
        
        return participants

    async def _generate_options(
        self,
        context: DecisionContext,
        insights: List[Insight],
        participants: Set[str],
    ) -> List[Dict[str, Any]]:
        """Generate decision options based on insights."""
        options = []
        
        # Generate options from aggregated insights
        for insight in insights:
            option = {
                "option": insight.data,
                "confidence": insight.confidence,
                "reasoning": [f"Based on {insight.source.value} insight"],
                "expected_outcome": {},
            }
            options.append(option)
        
        # Add default/fallback option
        options.append({
            "option": {"action": "maintain_current"},
            "confidence": 0.5,
            "reasoning": ["Fallback: maintain current state"],
            "expected_outcome": {},
        })
        
        return options

    async def _evaluate_options(
        self,
        context: DecisionContext,
        options: List[Dict[str, Any]],
        insights: List[Insight],
    ) -> Dict[str, Any]:
        """Evaluate options and select best one."""
        if not options:
            return {
                "option": {},
                "confidence": 0.0,
                "reasoning": ["No options available"],
                "expected_outcome": {},
            }
        
        # Score each option
        scored = []
        for opt in options:
            score = self._score_option(opt, context, insights)
            scored.append({**opt, "score": score})
        
        # Return highest scoring option
        best = max(scored, key=lambda x: x["score"])
        return best

    def _score_option(
        self, option: Dict[str, Any], context: DecisionContext, insights: List[Insight]
    ) -> float:
        """Score an option based on confidence, constraints, and priority."""
        score = option["confidence"]
        
        # Boost score for high-priority decisions
        score *= (1.0 + context.priority)
        
        # Reduce score if option violates constraints
        if context.constraints:
            # Simple constraint check (extend as needed)
            score *= 0.9
        
        return score

    def _find_similar_contexts(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find similar past contexts for prediction."""
        similar = []
        for decision in self.decision_history:
            similarity = self._calculate_similarity(context, decision.chosen_option)
            if similarity > 0.7:
                similar.append({
                    "decision": decision,
                    "similarity": similarity,
                })
        return similar

    def _calculate_similarity(self, ctx1: Dict[str, Any], ctx2: Dict[str, Any]) -> float:
        """Calculate similarity between two contexts."""
        # Simple similarity: shared keys
        keys1 = set(ctx1.keys())
        keys2 = set(ctx2.keys())
        if not keys1 or not keys2:
            return 0.0
        shared = keys1 & keys2
        return len(shared) / max(len(keys1), len(keys2))

    def _extract_patterns(self, similar_contexts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Extract behavioral patterns from similar contexts."""
        if not similar_contexts:
            return {}
        
        return {
            "count": len(similar_contexts),
            "avg_confidence": sum(
                ctx["decision"].confidence for ctx in similar_contexts
            ) / len(similar_contexts),
        }

    def _predict_outcomes(
        self, patterns: Dict[str, Any], context: Dict[str, Any]
    ) -> List[str]:
        """Predict likely outcomes."""
        return ["outcome_a", "outcome_b"]  # Placeholder

    def _predict_resources(
        self, patterns: Dict[str, Any], context: Dict[str, Any]
    ) -> Dict[str, float]:
        """Predict resource requirements."""
        return {"cpu": 0.5, "memory_mb": 512}  # Placeholder

    def _predict_bottlenecks(
        self, patterns: Dict[str, Any], context: Dict[str, Any]
    ) -> List[str]:
        """Predict potential bottlenecks."""
        return []  # Placeholder

    def _predict_optimizations(
        self, patterns: Dict[str, Any], context: Dict[str, Any]
    ) -> List[str]:
        """Predict optimization opportunities."""
        return []  # Placeholder

    def _calculate_prediction_confidence(self, patterns: Dict[str, Any]) -> float:
        """Calculate confidence in predictions."""
        if not patterns or patterns.get("count", 0) == 0:
            return 0.5
        return min(patterns.get("avg_confidence", 0.5) * 1.2, 1.0)

    async def _update_learning_patterns(
        self, decision: Decision, actual_outcome: Dict[str, Any]
    ):
        """Update learning patterns based on decision outcome."""
        # Compare expected vs actual outcome
        pattern_key = f"{decision.decision_type.value}_pattern"
        
        if pattern_key not in self.learning_patterns:
            self.learning_patterns[pattern_key] = {
                "decisions": 0,
                "successes": 0,
                "avg_confidence": 0.0,
            }
        
        pattern = self.learning_patterns[pattern_key]
        pattern["decisions"] += 1
        
        # Simple success metric: did we achieve expected outcome?
        if self._outcome_matches_expectation(decision.expected_outcome, actual_outcome):
            pattern["successes"] += 1
        
        # Update average confidence
        pattern["avg_confidence"] = (
            pattern["avg_confidence"] * (pattern["decisions"] - 1) + decision.confidence
        ) / pattern["decisions"]

    def _outcome_matches_expectation(
        self, expected: Dict[str, Any], actual: Dict[str, Any]
    ) -> bool:
        """Check if actual outcome matches expected outcome."""
        # Simple match: check if all expected keys are present
        return all(k in actual for k in expected.keys())
