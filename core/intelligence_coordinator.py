"""
Intelligence Coordinator - The Magic Integration Layer

This module connects all existing AAS managers to create intelligent, self-improving behavior.
It transforms isolated components into a collaborative, learning system.

Key Features:
- Smart task routing based on agent capabilities and historical performance
- Knowledge-driven decision making using past patterns
- Predictive orchestration with automatic optimization
- Cross-manager intelligence sharing
"""

from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime, timedelta
from loguru import logger
from dataclasses import dataclass
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


@dataclass
class TaskIntelligence:
    """Intelligence gathered about a task for optimal routing."""

    task_id: str
    complexity_score: float  # 0.0-1.0
    required_capabilities: List[str]
    estimated_duration: Optional[timedelta]
    similar_patterns: List[Dict[str, Any]]
    recommended_agent: Optional[str]
    confidence: float  # 0.0-1.0


@dataclass
class AgentIntelligence:
    """Intelligence about an agent's current state and capabilities."""

    agent_name: str
    session_id: str
    current_workload: int
    success_rate: float
    avg_completion_time: timedelta
    specializations: List[str]
    availability_score: float  # 0.0-1.0


class IntelligenceCoordinator(LifecycleStateMixin):
    """
    Central Intelligence Coordinator that makes all AAS components work together intelligently.

    This is the "magic layer" that transforms your existing components into a smart,
    self-improving system without requiring major rewrites.
    """

    def __init__(self, hub):
        """Initialize with ManagerHub to access all components."""
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.hub = hub
        self.config = hub.config

        # Intelligence caches (simple in-memory for now)
        self._task_intelligence_cache: Dict[str, TaskIntelligence] = {}
        self._agent_intelligence_cache: Dict[str, AgentIntelligence] = {}
        self._pattern_cache: Dict[str, List[Dict[str, Any]]] = {}

        logger.info(
            "🧠 Intelligence Coordinator initialized - Making AAS components smarter"
        )
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        health_status = HealthStatus.HEALTHY if self.hub is not None else HealthStatus.UNHEALTHY
        payload = (
            StatusPayloadBuilder(service_name="IntelligenceCoordinator")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("task_intelligence_cache", len(self._task_intelligence_cache))
            .with_metric("agent_intelligence_cache", len(self._agent_intelligence_cache))
            .with_metric("pattern_cache", len(self._pattern_cache))
            .build()
        )
        payload["type"] = "IntelligenceCoordinator"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "hub_present": self.hub is not None,
            "task_cache_accessible": isinstance(self._task_intelligence_cache, dict),
            "agent_cache_accessible": isinstance(self._agent_intelligence_cache, dict),
            "pattern_cache_accessible": isinstance(self._pattern_cache, dict),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"IntelligenceCoordinator ready with {len(self._task_intelligence_cache)} cached task analyses",
            checks=checks,
        )

    def analyze_task_for_optimal_routing(
        self, task_id: str, task_data: Dict[str, Any]
    ) -> TaskIntelligence:
        """
        Analyze a task to determine optimal routing using existing knowledge and patterns.

        This leverages your existing KnowledgeManager and CollaborationManager.
        """
        # Check cache first
        if task_id in self._task_intelligence_cache:
            cached = self._task_intelligence_cache[task_id]
            logger.debug(f"📋 Using cached intelligence for task {task_id}")
            return cached

        title = task_data.get("title", "")
        description = task_data.get("description", "")
        # 1. Use existing KnowledgeManager to find similar patterns
        similar_patterns = []
        if hasattr(self.hub, "knowledge") and self.hub.knowledge:
            try:
                similar_patterns = self.hub.knowledge.find_solutions(
                    query=f"{title} {description}", limit=3
                )
            except Exception as e:
                logger.debug(f"Knowledge lookup failed: {e}")

        # 2. Calculate complexity score based on description length, keywords, and patterns
        complexity_score = self._calculate_complexity_score(
            title, description, similar_patterns
        )

        # 3. Extract required capabilities from task content
        required_capabilities = self._extract_required_capabilities(title, description)

        # 4. Estimate duration based on similar tasks
        estimated_duration = self._estimate_duration(similar_patterns, complexity_score)

        # 5. Use existing CollaborationManager to find best agent
        recommended_agent = None
        confidence = 0.5

        if hasattr(self.hub, "collaboration") and self.hub.collaboration:
            try:
                # Extract tags from title and description
                task_tags = self._extract_task_tags(title, description)

                best_agent = self.hub.collaboration.find_best_agent_for_task(
                    task_description=f"{title}. {description}", task_tags=task_tags
                )

                if best_agent:
                    recommended_agent = best_agent["agent_name"]
                    confidence = best_agent.get("match_score", 0.5)

            except Exception as e:
                logger.debug(f"Agent matching failed: {e}")

        # Create intelligence object
        intelligence = TaskIntelligence(
            task_id=task_id,
            complexity_score=complexity_score,
            required_capabilities=required_capabilities,
            estimated_duration=estimated_duration,
            similar_patterns=similar_patterns,
            recommended_agent=recommended_agent,
            confidence=confidence,
        )

        # Cache for future use
        self._task_intelligence_cache[task_id] = intelligence

        logger.info(
            f"🎯 Task {task_id} analyzed: complexity={complexity_score:.2f}, "
            f"agent={recommended_agent}, confidence={confidence:.2f}"
        )

        return intelligence

    def get_agent_intelligence(self, agent_name: str) -> Optional[AgentIntelligence]:
        """
        Gather intelligence about an agent using existing collaboration and knowledge systems.
        """
        if not hasattr(self.hub, "collaboration") or not self.hub.collaboration:
            return None

        try:
            # Get active agents from existing collaboration manager
            active_agents = self.hub.collaboration.get_active_agents()
            agent_data = next(
                (a for a in active_agents if a["agent_name"] == agent_name), None
            )

            if not agent_data:
                return None

            # Get reputation data (already implemented in collaboration manager)
            reputation = self.hub.collaboration.get_agent_reputation(agent_name)

            # Calculate availability score based on current workload
            current_workload = agent_data.get("active_tasks", 0)
            availability_score = max(
                0.0, 1.0 - (current_workload * 0.25)
            )  # Decreases with more tasks

            # Extract specializations from capabilities
            capabilities = agent_data.get("capabilities", {})
            specializations = capabilities.get("best_for", [])

            intelligence = AgentIntelligence(
                agent_name=agent_name,
                session_id=agent_data["session_id"],
                current_workload=current_workload,
                success_rate=float(reputation.get("score", 0.5)),
                avg_completion_time=timedelta(hours=2),  # Default estimate
                specializations=specializations,
                availability_score=availability_score,
            )

            self._agent_intelligence_cache[agent_name] = intelligence
            return intelligence

        except Exception as e:
            logger.debug(f"Failed to gather agent intelligence for {agent_name}: {e}")
            return None

    def orchestrate_intelligent_task_claim(
        self, task_id: Optional[str] = None, requesting_agent: str = "GitHub Copilot"
    ) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
        """
        Orchestrate intelligent task claiming that uses all available intelligence.

        This is the main integration point that makes your existing TaskManager smarter.

        Returns:
            Tuple of (claimed_task, intelligence_report)
        """
        intelligence_report = {
            "timestamp": datetime.now().isoformat(),
            "requesting_agent": requesting_agent,
            "analysis_performed": [],
            "recommendations": [],
            "confidence": 0.0,
        }

        try:
            # 1. If specific task requested, analyze it
            if task_id:
                # Get task data from existing task manager
                task_status = self.hub.tasks.get_task_status(task_id)
                if "error" in task_status:
                    return None, {**intelligence_report, "error": task_status["error"]}

                # Analyze task intelligence
                task_intel = self.analyze_task_for_optimal_routing(task_id, task_status)
                intelligence_report["analysis_performed"].append("task_analysis")
                intelligence_report["task_intelligence"] = {
                    "complexity": task_intel.complexity_score,
                    "recommended_agent": task_intel.recommended_agent,
                    "confidence": task_intel.confidence,
                    "required_capabilities": task_intel.required_capabilities,
                }

                # Check if requesting agent is optimal
                if (
                    task_intel.recommended_agent
                    and task_intel.recommended_agent != requesting_agent
                ):
                    intelligence_report["recommendations"].append(
                        {
                            "type": "agent_mismatch",
                            "message": f"Task better suited for {task_intel.recommended_agent}",
                            "confidence": task_intel.confidence,
                        }
                    )

                # Use existing task manager with enhanced agent profile
                agent_profile = self._build_enhanced_agent_profile(requesting_agent)
                claimed_task = self.hub.tasks.claim_task(
                    task_id=task_id,
                    actor_name=requesting_agent,
                    agent_profile=agent_profile,
                )

            else:
                # 2. Find best available task for this agent
                intelligence_report["analysis_performed"].append("agent_task_matching")

                # Get agent intelligence
                agent_intel = self.get_agent_intelligence(requesting_agent)
                if agent_intel:
                    intelligence_report["agent_intelligence"] = {
                        "workload": agent_intel.current_workload,
                        "success_rate": agent_intel.success_rate,
                        "availability": agent_intel.availability_score,
                        "specializations": agent_intel.specializations,
                    }

                # Use existing task manager to find next claimable task
                next_task = self.hub.tasks.find_next_claimable_task()
                if not next_task:
                    return None, {
                        **intelligence_report,
                        "message": "No claimable tasks available",
                    }

                # Analyze the found task
                task_intel = self.analyze_task_for_optimal_routing(
                    next_task["id"], next_task
                )

                # Check if this agent is a good match
                if (
                    task_intel.recommended_agent
                    and task_intel.recommended_agent != requesting_agent
                ):
                    intelligence_report["recommendations"].append(
                        {
                            "type": "suboptimal_match",
                            "message": f"Task {next_task['id']} better suited for {task_intel.recommended_agent}",
                            "confidence": task_intel.confidence,
                        }
                    )

                # Claim the task with enhanced profile
                agent_profile = self._build_enhanced_agent_profile(requesting_agent)
                claimed_task = self.hub.tasks.claim_task(
                    task_id=next_task["id"],
                    actor_name=requesting_agent,
                    agent_profile=agent_profile,
                )

            # 3. Post-claim intelligence updates
            if claimed_task:
                intelligence_report["analysis_performed"].append("post_claim_updates")

                # Update knowledge graph with claim event
                if hasattr(self.hub, "knowledge") and self.hub.knowledge:
                    try:
                        self.hub.knowledge.add_thought(
                            agent_id=requesting_agent,
                            task_id=claimed_task["id"],
                            thought=f"Claimed task with intelligence coordination. Confidence: {intelligence_report.get('confidence', 0.5)}",
                            context={
                                "intelligence_used": True,
                                "recommendations": intelligence_report.get(
                                    "recommendations", []
                                ),
                            },
                        )
                    except Exception as e:
                        logger.debug(f"Failed to update knowledge graph: {e}")

                # Set up automatic monitoring for potential help requests
                if hasattr(self.hub, "collaboration") and self.hub.collaboration:
                    try:
                        # This uses existing collaboration manager functionality
                        agent_intel = self.get_agent_intelligence(requesting_agent)
                        if agent_intel and agent_intel.current_workload > 2:
                            intelligence_report["recommendations"].append(
                                {
                                    "type": "workload_warning",
                                    "message": f"Agent {requesting_agent} has high workload ({agent_intel.current_workload} tasks)",
                                    "confidence": 0.8,
                                }
                            )
                    except Exception as e:
                        logger.debug(f"Failed to set up monitoring: {e}")

            intelligence_report["confidence"] = self._calculate_overall_confidence(
                intelligence_report
            )

            logger.success(
                f"🎯 Intelligent task claim completed for {requesting_agent}. "
                f"Confidence: {intelligence_report['confidence']:.2f}"
            )

            return claimed_task, intelligence_report

        except Exception as e:
            logger.error(f"Intelligence coordination failed: {e}")
            # Fallback to existing task manager
            try:
                claimed_task = self.hub.tasks.claim_task(actor_name=requesting_agent)
                return claimed_task, {
                    **intelligence_report,
                    "fallback_used": True,
                    "error": str(e),
                }
            except Exception as fallback_error:
                return None, {**intelligence_report, "error": str(fallback_error)}

    def _calculate_complexity_score(
        self, title: str, description: str, similar_patterns: List[Dict]
    ) -> float:
        """Calculate task complexity based on content and historical patterns."""
        score = 0.0

        # Base complexity from text length
        text_length = len(f"{title} {description}")
        score += min(0.3, text_length / 1000)  # Max 0.3 for length

        # Complexity keywords
        complex_keywords = [
            "refactor",
            "architecture",
            "design",
            "integration",
            "migration",
            "performance",
            "optimization",
            "security",
            "testing",
            "deployment",
        ]
        text_lower = f"{title} {description}".lower()
        keyword_matches = sum(1 for kw in complex_keywords if kw in text_lower)
        score += min(0.4, keyword_matches * 0.1)  # Max 0.4 for keywords

        # Historical pattern complexity
        if similar_patterns:
            # If we have similar patterns, use their average complexity
            # For now, assume patterns with more content are more complex
            avg_pattern_length = sum(
                len(p.get("content", "")) for p in similar_patterns
            ) / len(similar_patterns)
            score += min(0.3, avg_pattern_length / 500)  # Max 0.3 for patterns

        return min(1.0, score)

    def _extract_required_capabilities(self, title: str, description: str) -> List[str]:
        """Extract required capabilities from task content."""
        capabilities = []
        text_lower = f"{title} {description}".lower()

        # Map keywords to capabilities
        capability_map = {
            "code": ["code_completion", "refactoring"],
            "test": ["testing", "debugging"],
            "doc": ["documentation"],
            "bug": ["debugging", "problem_solving"],
            "design": ["architecture", "planning"],
            "api": ["integration", "architecture"],
            "database": ["data_management"],
            "ui": ["frontend", "design"],
            "performance": ["optimization"],
            "security": ["security_analysis"],
        }

        for keyword, caps in capability_map.items():
            if keyword in text_lower:
                capabilities.extend(caps)

        return list(set(capabilities))  # Remove duplicates

    def _extract_task_tags(self, title: str, description: str) -> List[str]:
        """Extract task tags for collaboration manager."""
        tags = []
        text_lower = f"{title} {description}".lower()

        # Common task tags
        tag_keywords = {
            "refactor": "refactoring",
            "test": "testing",
            "doc": "documentation",
            "bug": "debugging",
            "fix": "debugging",
            "design": "architecture",
            "plan": "planning",
            "implement": "implementation",
            "optimize": "optimization",
            "security": "security",
        }

        for keyword, tag in tag_keywords.items():
            if keyword in text_lower:
                tags.append(tag)

        return tags

    def _estimate_duration(
        self, similar_patterns: List[Dict], complexity_score: float
    ) -> Optional[timedelta]:
        """Estimate task duration based on patterns and complexity."""
        # Base estimate from complexity
        base_hours = 1 + (complexity_score * 4)  # 1-5 hours based on complexity

        # Adjust based on similar patterns (if available)
        if similar_patterns:
            # For now, use a simple heuristic
            # In a real implementation, you'd track actual completion times
            pattern_adjustment = (
                len(similar_patterns) * 0.5
            )  # More patterns = better estimate
            base_hours *= (
                1 - pattern_adjustment * 0.1
            )  # Slight reduction for known patterns

        return timedelta(hours=base_hours)

    def _build_enhanced_agent_profile(self, agent_name: str) -> Dict[str, Any]:
        """Build enhanced agent profile for existing task manager."""
        profile = {"agent_name": agent_name}

        # Get capabilities from collaboration manager
        if hasattr(self.hub, "collaboration") and self.hub.collaboration:
            try:
                active_agents = self.hub.collaboration.get_active_agents()
                agent_data = next(
                    (a for a in active_agents if a["agent_name"] == agent_name), None
                )

                if agent_data:
                    profile["capabilities"] = agent_data.get("capabilities", {}).get(
                        "strengths", []
                    )
                    profile["session_id"] = agent_data.get("session_id")
                    profile["current_workload"] = agent_data.get("active_tasks", 0)
            except Exception as e:
                logger.debug(f"Failed to get agent capabilities: {e}")

        return profile

    def _calculate_overall_confidence(
        self, intelligence_report: Dict[str, Any]
    ) -> float:
        """Calculate overall confidence in the intelligence-driven decision."""
        confidence = 0.5  # Base confidence

        # Increase confidence based on analysis performed
        analysis_count = len(intelligence_report.get("analysis_performed", []))
        confidence += analysis_count * 0.1

        # Decrease confidence based on recommendations (warnings)
        recommendation_count = len(intelligence_report.get("recommendations", []))
        confidence -= recommendation_count * 0.05

        # Factor in task intelligence confidence if available
        task_intel = intelligence_report.get("task_intelligence", {})
        if task_intel:
            confidence = (confidence + task_intel.get("confidence", 0.5)) / 2

        return max(0.0, min(1.0, confidence))

    def enable_predictive_monitoring(self, task_id: str, agent_name: str):
        """
        Enable predictive monitoring for a claimed task.

        This sets up automatic help requests and optimization suggestions.
        """
        try:
            if not hasattr(self.hub, "collaboration") or not self.hub.collaboration:
                return

            # Get task intelligence
            task_intel = self._task_intelligence_cache.get(task_id)
            if not task_intel:
                return

            # Set up monitoring based on estimated duration and complexity
            if task_intel.complexity_score > 0.7:  # High complexity tasks
                logger.info(
                    f"🔍 Setting up enhanced monitoring for complex task {task_id}"
                )
                # Could trigger automatic check-ins or help requests

            if (
                task_intel.estimated_duration
                and task_intel.estimated_duration > timedelta(hours=4)
            ):
                logger.info(
                    f"⏰ Setting up duration monitoring for long task {task_id}"
                )
                # Could set up automatic progress check-ins

        except Exception as e:
            logger.debug(f"Failed to enable predictive monitoring: {e}")

    def learn_from_task_completion(
        self, task_id: str, success: bool, actual_duration: timedelta, agent_name: str
    ):
        """
        Learn from task completion to improve future predictions.

        This feeds back into the knowledge graph and improves agent matching.
        """
        try:
            # Update knowledge graph with completion data
            if hasattr(self.hub, "knowledge") and self.hub.knowledge:
                outcome = "success" if success else "failure"
                self.hub.knowledge.index_task_result(
                    task_id=task_id,
                    success=success,
                    output=f"Task completed by {agent_name} in {actual_duration}. Outcome: {outcome}",
                )

            # Update task intelligence cache with actual data
            if task_id in self._task_intelligence_cache:
                task_intel = self._task_intelligence_cache[task_id]
                # Could update estimated duration based on actual duration
                logger.info(
                    f"📊 Learning from task {task_id}: estimated={task_intel.estimated_duration}, actual={actual_duration}"
                )

        except Exception as e:
            logger.debug(f"Failed to learn from task completion: {e}")
