"""
Merlin Swarm - Distributed Agent Collective with Shared Consciousness

This module extends the existing Merlin system to create a distributed
agent collective that can:
1. Coordinate multiple agents for complex problem-solving
2. Share knowledge and experience across all agents
3. Make collective decisions through consensus mechanisms
4. Distribute tasks optimally across the swarm
5. Learn and evolve as a collective intelligence

The swarm integrates with the Hive Core to provide enhanced intelligence
capabilities while maintaining compatibility with existing Merlin agents.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger
import statistics

from core.hive_core import (
    ComponentInsight,
    IntelligenceSource,
)


class SwarmRole(Enum):
    """Roles that agents can play in the swarm."""

    COORDINATOR = "coordinator"  # Coordinates swarm activities
    RESEARCHER = "researcher"  # Gathers information and analyzes
    STRATEGIST = "strategist"  # Plans and designs solutions
    IMPLEMENTER = "implementer"  # Executes tasks and builds solutions
    REVIEWER = "reviewer"  # Reviews and validates work
    SPECIALIST = "specialist"  # Domain-specific expertise
    GENERALIST = "generalist"  # Broad capabilities across domains


class SwarmTaskType(Enum):
    """Types of tasks that can be handled by the swarm."""

    RESEARCH = "research"  # Information gathering and analysis
    PLANNING = "planning"  # Strategic planning and design
    IMPLEMENTATION = "implementation"  # Code/solution development
    REVIEW = "review"  # Quality assurance and validation
    OPTIMIZATION = "optimization"  # Performance and efficiency improvements
    PROBLEM_SOLVING = "problem_solving"  # Complex problem resolution
    LEARNING = "learning"  # Knowledge acquisition and skill development


class ConsensusType(Enum):
    """Types of consensus mechanisms for decision-making."""

    UNANIMOUS = "unanimous"  # All agents must agree
    MAJORITY = "majority"  # More than 50% agreement
    SUPERMAJORITY = "supermajority"  # 2/3 or more agreement
    WEIGHTED = "weighted"  # Weighted by agent expertise/confidence
    DELEGATED = "delegated"  # Delegate to most qualified agent
    HYBRID = "hybrid"  # Combination of mechanisms


@dataclass
class AgentProfile:
    """Profile of an agent in the swarm."""

    agent_id: str
    name: str
    role: SwarmRole
    capabilities: List[str]
    expertise_areas: List[str]
    performance_metrics: Dict[str, float] = field(default_factory=dict)
    availability: float = 1.0  # 0.0-1.0
    current_load: float = 0.0  # 0.0-1.0
    last_active: datetime = field(default_factory=datetime.now)
    swarm_reputation: float = 0.8  # 0.0-1.0
    collaboration_history: List[str] = field(default_factory=list)


@dataclass
class SwarmTask:
    """Task that can be distributed across the swarm."""

    task_id: str
    task_type: SwarmTaskType
    description: str
    requirements: Dict[str, Any]
    priority: float = 0.5  # 0.0-1.0
    deadline: Optional[datetime] = None
    assigned_agents: List[str] = field(default_factory=list)
    status: str = "pending"
    created_at: datetime = field(default_factory=datetime.now)
    estimated_effort: Optional[timedelta] = None
    dependencies: List[str] = field(default_factory=list)


@dataclass
class SwarmProposal:
    """Proposal for solving a problem or making a decision."""

    proposal_id: str
    proposer_id: str
    title: str
    description: str
    solution_approach: Dict[str, Any]
    estimated_effort: timedelta
    confidence: float  # 0.0-1.0
    supporting_evidence: List[str] = field(default_factory=list)
    potential_risks: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class ConsensusVote:
    """Vote on a proposal or decision."""

    vote_id: str
    voter_id: str
    proposal_id: str
    vote: str  # "approve", "reject", "abstain"
    confidence: float  # 0.0-1.0
    reasoning: str
    cast_at: datetime = field(default_factory=datetime.now)


@dataclass
class CollectiveMemoryEntry:
    """Entry in the collective memory system."""

    memory_id: str
    content_type: str  # "experience", "knowledge", "pattern", "solution"
    content: Dict[str, Any]
    source_agent: str
    relevance_tags: List[str] = field(default_factory=list)
    usage_count: int = 0
    success_rate: float = 0.5
    created_at: datetime = field(default_factory=datetime.now)
    last_accessed: datetime = field(default_factory=datetime.now)


class AgentCollective:
    """
    Manages the collective of Merlin agents with swarm intelligence.

    This collective enables agents to work together more effectively
    through coordination, shared knowledge, and collective decision-making.
    """

    def __init__(self, hive_core=None):
        """Initialize the agent collective."""
        self.hive_core = hive_core
        self.agents: Dict[str, AgentProfile] = {}
        self.active_tasks: Dict[str, SwarmTask] = {}
        self.task_history: List[SwarmTask] = []
        self.swarm_metrics: Dict[str, Any] = {}

        # Swarm coordination
        self.coordination_strategies = {
            SwarmTaskType.RESEARCH: self._coordinate_research_task,
            SwarmTaskType.PLANNING: self._coordinate_planning_task,
            SwarmTaskType.IMPLEMENTATION: self._coordinate_implementation_task,
            SwarmTaskType.REVIEW: self._coordinate_review_task,
            SwarmTaskType.OPTIMIZATION: self._coordinate_optimization_task,
            SwarmTaskType.PROBLEM_SOLVING: self._coordinate_problem_solving_task,
        }

        logger.info("🐝 Agent Collective initialized")

    async def register_agent(self, agent_profile: AgentProfile):
        """Register an agent with the collective."""
        self.agents[agent_profile.agent_id] = agent_profile

        # Update swarm metrics
        await self._update_swarm_metrics()

        # Notify hive core of new agent
        if self.hive_core:
            insight = ComponentInsight(
                source=IntelligenceSource.MERLIN_SWARM,
                component_id="agent_collective",
                insight_type="agent_joined",
                data={
                    "agent_id": agent_profile.agent_id,
                    "role": agent_profile.role.value,
                    "capabilities": agent_profile.capabilities,
                },
                confidence=0.9,
            )
            await self.hive_core.swarm_intelligence.collect_insight(insight)

        logger.info(
            f"🤖 Registered agent {agent_profile.name} ({agent_profile.role.value}) with collective"
        )

    async def form_task_swarm(self, task: SwarmTask) -> List[str]:
        """Form optimal agent swarm for a complex task."""
        logger.info(f"🎯 Forming swarm for task: {task.description}")

        # Analyze task requirements
        required_capabilities = self._extract_required_capabilities(task)
        optimal_team_size = self._calculate_optimal_team_size(task)

        # Find candidate agents
        candidates = await self._find_candidate_agents(task, required_capabilities)

        # Select optimal team
        selected_agents = await self._select_optimal_team(
            candidates, optimal_team_size, task
        )

        # Assign agents to task
        task.assigned_agents = selected_agents
        task.status = "assigned"
        self.active_tasks[task.task_id] = task

        # Update agent loads
        for agent_id in selected_agents:
            if agent_id in self.agents:
                self.agents[agent_id].current_load += 0.2  # Increase load

        logger.success(
            f"✅ Formed swarm of {len(selected_agents)} agents for task {task.task_id}"
        )
        return selected_agents

    async def coordinate_swarm_execution(self, task_id: str) -> Dict[str, Any]:
        """Coordinate parallel execution across agent swarm."""
        if task_id not in self.active_tasks:
            raise ValueError(f"Task {task_id} not found in active tasks")

        task = self.active_tasks[task_id]
        logger.info(f"🎼 Coordinating swarm execution for task: {task.description}")

        # Get coordination strategy for task type
        coordination_strategy = self.coordination_strategies.get(
            task.task_type, self._coordinate_generic_task
        )

        # Execute coordination strategy
        execution_plan = await coordination_strategy(task)

        # Execute the plan
        results = await self._execute_coordination_plan(task, execution_plan)

        # Aggregate results
        final_result = await self._aggregate_swarm_results(task, results)

        # Update task status
        task.status = "completed"
        self.task_history.append(task)
        del self.active_tasks[task_id]

        # Update agent loads
        for agent_id in task.assigned_agents:
            if agent_id in self.agents:
                self.agents[agent_id].current_load = max(
                    0.0, self.agents[agent_id].current_load - 0.2
                )

        # Learn from execution
        await self._learn_from_execution(task, final_result)

        logger.success(f"✅ Completed swarm execution for task {task_id}")
        return final_result

    async def get_collective_status(self) -> Dict[str, Any]:
        """Get comprehensive status of the agent collective."""
        active_agents = len([a for a in self.agents.values() if a.availability > 0.5])
        avg_load = (
            statistics.mean([a.current_load for a in self.agents.values()])
            if self.agents
            else 0.0
        )

        return {
            "total_agents": len(self.agents),
            "active_agents": active_agents,
            "active_tasks": len(self.active_tasks),
            "completed_tasks": len(self.task_history),
            "average_load": avg_load,
            "swarm_health": await self._assess_swarm_health(),
            "role_distribution": self._get_role_distribution(),
            "capability_coverage": self._get_capability_coverage(),
        }

    def _extract_required_capabilities(self, task: SwarmTask) -> List[str]:
        """Extract required capabilities from task requirements."""
        capabilities = []

        # Extract from task type
        type_capabilities = {
            SwarmTaskType.RESEARCH: ["information_gathering", "analysis", "synthesis"],
            SwarmTaskType.PLANNING: ["strategic_thinking", "design", "architecture"],
            SwarmTaskType.IMPLEMENTATION: ["coding", "development", "testing"],
            SwarmTaskType.REVIEW: ["quality_assurance", "validation", "feedback"],
            SwarmTaskType.OPTIMIZATION: [
                "performance_analysis",
                "efficiency",
                "tuning",
            ],
            SwarmTaskType.PROBLEM_SOLVING: [
                "debugging",
                "troubleshooting",
                "creativity",
            ],
        }

        capabilities.extend(type_capabilities.get(task.task_type, []))

        # Extract from task requirements
        if "required_capabilities" in task.requirements:
            capabilities.extend(task.requirements["required_capabilities"])

        # Extract from description (simple keyword matching)
        description_lower = task.description.lower()
        capability_keywords = {
            "python": "python_programming",
            "javascript": "javascript_programming",
            "database": "database_management",
            "api": "api_development",
            "testing": "testing",
            "documentation": "documentation",
            "security": "security_analysis",
        }

        for keyword, capability in capability_keywords.items():
            if keyword in description_lower:
                capabilities.append(capability)

        return list(set(capabilities))  # Remove duplicates

    def _calculate_optimal_team_size(self, task: SwarmTask) -> int:
        """Calculate optimal team size for a task."""
        base_size = 1

        # Adjust based on task type
        type_adjustments = {
            SwarmTaskType.RESEARCH: 2,  # Research benefits from multiple perspectives
            SwarmTaskType.PLANNING: 3,  # Planning needs diverse input
            SwarmTaskType.IMPLEMENTATION: 2,  # Implementation can be parallelized
            SwarmTaskType.REVIEW: 2,  # Review needs multiple reviewers
            SwarmTaskType.OPTIMIZATION: 1,  # Optimization often needs focused expertise
            SwarmTaskType.PROBLEM_SOLVING: 3,  # Problem-solving benefits from collaboration
        }

        base_size = type_adjustments.get(task.task_type, 2)

        # Adjust based on task complexity
        complexity = task.requirements.get("complexity", "medium")
        if complexity == "high":
            base_size += 1
        elif complexity == "low":
            base_size = max(1, base_size - 1)

        # Adjust based on priority
        if task.priority > 0.8:
            base_size += 1  # High priority tasks get more resources

        return min(base_size, 5)  # Cap at 5 agents to avoid coordination overhead

    async def _find_candidate_agents(
        self, task: SwarmTask, required_capabilities: List[str]
    ) -> List[AgentProfile]:
        """Find candidate agents for a task."""
        candidates = []

        for agent in self.agents.values():
            # Check availability
            if agent.availability < 0.3 or agent.current_load > 0.8:
                continue

            # Check capability match
            capability_match = len(set(agent.capabilities) & set(required_capabilities))
            if capability_match == 0:
                continue

            # Calculate suitability score
            suitability = await self._calculate_agent_suitability(
                agent, task, required_capabilities
            )
            if suitability > 0.3:  # Minimum suitability threshold
                candidates.append(agent)

        # Sort by suitability
        candidates.sort(
            key=lambda a: self._get_agent_suitability_score(a, task), reverse=True
        )

        return candidates

    async def _calculate_agent_suitability(
        self, agent: AgentProfile, task: SwarmTask, required_capabilities: List[str]
    ) -> float:
        """Calculate how suitable an agent is for a task."""
        score = 0.0

        # Capability match score (40% weight)
        capability_match = len(set(agent.capabilities) & set(required_capabilities))
        total_required = len(required_capabilities)
        capability_score = (
            capability_match / total_required if total_required > 0 else 0.0
        )
        score += capability_score * 0.4

        # Availability score (20% weight)
        availability_score = agent.availability * (1.0 - agent.current_load)
        score += availability_score * 0.2

        # Performance score (20% weight)
        performance_score = agent.performance_metrics.get("success_rate", 0.5)
        score += performance_score * 0.2

        # Reputation score (10% weight)
        score += agent.swarm_reputation * 0.1

        # Role match score (10% weight)
        role_match = self._calculate_role_match(agent.role, task.task_type)
        score += role_match * 0.1

        return min(score, 1.0)

    def _calculate_role_match(
        self, agent_role: SwarmRole, task_type: SwarmTaskType
    ) -> float:
        """Calculate how well an agent's role matches a task type."""
        role_task_affinity = {
            SwarmRole.RESEARCHER: {
                SwarmTaskType.RESEARCH: 1.0,
                SwarmTaskType.PROBLEM_SOLVING: 0.7,
                SwarmTaskType.PLANNING: 0.5,
            },
            SwarmRole.STRATEGIST: {
                SwarmTaskType.PLANNING: 1.0,
                SwarmTaskType.PROBLEM_SOLVING: 0.8,
                SwarmTaskType.OPTIMIZATION: 0.6,
            },
            SwarmRole.IMPLEMENTER: {
                SwarmTaskType.IMPLEMENTATION: 1.0,
                SwarmTaskType.OPTIMIZATION: 0.7,
                SwarmTaskType.PROBLEM_SOLVING: 0.6,
            },
            SwarmRole.REVIEWER: {
                SwarmTaskType.REVIEW: 1.0,
                SwarmTaskType.OPTIMIZATION: 0.6,
                SwarmTaskType.PROBLEM_SOLVING: 0.5,
            },
            SwarmRole.GENERALIST: {
                # Generalists have moderate affinity for all tasks
                task_type: 0.6
                for task_type in SwarmTaskType
            },
        }

        return role_task_affinity.get(agent_role, {}).get(task_type, 0.3)

    def _get_agent_suitability_score(
        self, agent: AgentProfile, task: SwarmTask
    ) -> float:
        """Get cached suitability score for sorting."""
        # This would be calculated in _calculate_agent_suitability
        # For now, return a simple score based on availability and reputation
        return agent.availability * (1.0 - agent.current_load) * agent.swarm_reputation

    async def _select_optimal_team(
        self, candidates: List[AgentProfile], team_size: int, task: SwarmTask
    ) -> List[str]:
        """Select optimal team from candidates."""
        if len(candidates) <= team_size:
            return [agent.agent_id for agent in candidates]

        # Use a simple greedy selection for now
        # In a more sophisticated implementation, this could use optimization algorithms
        selected = []
        remaining_candidates = candidates.copy()

        # First, select the best candidate
        if remaining_candidates:
            best_candidate = remaining_candidates.pop(0)
            selected.append(best_candidate.agent_id)

        # Then select complementary agents
        while len(selected) < team_size and remaining_candidates:
            best_complement = self._find_best_complement(
                selected, remaining_candidates, task
            )
            if best_complement:
                selected.append(best_complement.agent_id)
                remaining_candidates.remove(best_complement)
            else:
                break

        return selected

    def _find_best_complement(
        self,
        selected_agents: List[str],
        candidates: List[AgentProfile],
        task: SwarmTask,
    ) -> Optional[AgentProfile]:
        """Find the best complementary agent for the current team."""
        if not candidates:
            return None

        # Get capabilities of already selected agents
        selected_capabilities = set()
        selected_roles = set()

        for agent_id in selected_agents:
            if agent_id in self.agents:
                agent = self.agents[agent_id]
                selected_capabilities.update(agent.capabilities)
                selected_roles.add(agent.role)

        # Score candidates based on complementarity
        best_candidate = None
        best_score = 0.0

        for candidate in candidates:
            # Score based on new capabilities brought
            new_capabilities = set(candidate.capabilities) - selected_capabilities
            capability_score = (
                len(new_capabilities) / len(candidate.capabilities)
                if candidate.capabilities
                else 0.0
            )

            # Score based on role diversity
            role_score = 0.5 if candidate.role not in selected_roles else 0.0

            # Combined score
            total_score = capability_score * 0.7 + role_score * 0.3

            if total_score > best_score:
                best_score = total_score
                best_candidate = candidate

        return best_candidate

    async def _coordinate_research_task(self, task: SwarmTask) -> Dict[str, Any]:
        """Build an execution plan for research-oriented swarm tasks."""
        return {
            "mode": "parallel",
            "task_type": task.task_type.value,
            "steps": [
                {
                    "name": "collect_sources",
                    "agents": task.assigned_agents,
                    "payload": {
                        "query": task.description,
                        "requirements": task.requirements,
                    },
                },
                {
                    "name": "synthesize_findings",
                    "agents": task.assigned_agents,
                    "payload": {"focus": "consensus_summary"},
                },
            ],
        }

    async def _coordinate_planning_task(self, task: SwarmTask) -> Dict[str, Any]:
        """Build an execution plan for planning tasks."""
        return {
            "mode": "staged",
            "task_type": task.task_type.value,
            "steps": [
                {
                    "name": "draft_options",
                    "agents": task.assigned_agents,
                    "payload": {"goal": task.description},
                },
                {
                    "name": "evaluate_tradeoffs",
                    "agents": task.assigned_agents,
                    "payload": task.requirements,
                },
                {
                    "name": "finalize_plan",
                    "agents": task.assigned_agents,
                    "payload": {"format": "actionable_plan"},
                },
            ],
        }

    async def _coordinate_implementation_task(self, task: SwarmTask) -> Dict[str, Any]:
        """Build an execution plan for implementation tasks."""
        return {
            "mode": "parallel",
            "task_type": task.task_type.value,
            "steps": [
                {
                    "name": "implement_solution",
                    "agents": task.assigned_agents,
                    "payload": task.requirements,
                },
                {
                    "name": "validate_output",
                    "agents": task.assigned_agents,
                    "payload": {"checks": ["correctness", "completeness"]},
                },
            ],
        }

    async def _coordinate_review_task(self, task: SwarmTask) -> Dict[str, Any]:
        """Build an execution plan for review tasks."""
        return {
            "mode": "parallel",
            "task_type": task.task_type.value,
            "steps": [
                {
                    "name": "review_artifacts",
                    "agents": task.assigned_agents,
                    "payload": {"criteria": ["quality", "risk", "readability"]},
                },
                {
                    "name": "consolidate_feedback",
                    "agents": task.assigned_agents,
                    "payload": {"output": "review_summary"},
                },
            ],
        }

    async def _coordinate_optimization_task(self, task: SwarmTask) -> Dict[str, Any]:
        """Build an execution plan for optimization tasks."""
        return {
            "mode": "staged",
            "task_type": task.task_type.value,
            "steps": [
                {
                    "name": "baseline_assessment",
                    "agents": task.assigned_agents,
                    "payload": task.requirements,
                },
                {
                    "name": "propose_optimizations",
                    "agents": task.assigned_agents,
                    "payload": {"target": task.description},
                },
                {
                    "name": "prioritize_optimizations",
                    "agents": task.assigned_agents,
                    "payload": {"objective": "impact_vs_effort"},
                },
            ],
        }

    async def _coordinate_problem_solving_task(self, task: SwarmTask) -> Dict[str, Any]:
        """Build an execution plan for problem-solving tasks."""
        return {
            "mode": "hybrid",
            "task_type": task.task_type.value,
            "steps": [
                {
                    "name": "hypothesis_generation",
                    "agents": task.assigned_agents,
                    "payload": {"problem": task.description},
                },
                {
                    "name": "test_hypotheses",
                    "agents": task.assigned_agents,
                    "payload": task.requirements,
                },
                {
                    "name": "select_resolution",
                    "agents": task.assigned_agents,
                    "payload": {"strategy": "highest_confidence"},
                },
            ],
        }

    async def _coordinate_generic_task(self, task: SwarmTask) -> Dict[str, Any]:
        """Fallback execution plan when no specialized strategy exists."""
        return {
            "mode": "generic",
            "task_type": task.task_type.value,
            "steps": [
                {
                    "name": "execute",
                    "agents": task.assigned_agents,
                    "payload": {
                        "description": task.description,
                        "requirements": task.requirements,
                    },
                }
            ],
        }

    async def _execute_coordination_plan(
        self, task: SwarmTask, execution_plan: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Execute an in-memory coordination plan and return per-step results."""
        results: List[Dict[str, Any]] = []
        for step in execution_plan.get("steps", []):
            participants = [
                agent_id for agent_id in step.get("agents", []) if agent_id in self.agents
            ]
            results.append(
                {
                    "step": step.get("name", "unknown"),
                    "status": "completed",
                    "participants": participants,
                    "confidence": 0.8 if participants else 0.5,
                    "payload": step.get("payload", {}),
                }
            )
        return results

    async def _aggregate_swarm_results(
        self, task: SwarmTask, results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Aggregate step results into a compact task-level outcome."""
        confidences = [
            float(r.get("confidence", 0.0))
            for r in results
            if isinstance(r.get("confidence"), (int, float))
        ]
        avg_confidence = statistics.mean(confidences) if confidences else 0.0
        return {
            "task_id": task.task_id,
            "task_type": task.task_type.value,
            "status": "completed",
            "steps_completed": len(results),
            "average_confidence": avg_confidence,
            "results": results,
            "completed_at": datetime.now().isoformat(),
        }

    async def _learn_from_execution(
        self, task: SwarmTask, final_result: Dict[str, Any]
    ) -> None:
        """Update simple per-agent performance metrics from execution outcome."""
        confidence = float(final_result.get("average_confidence", 0.0))
        for agent_id in task.assigned_agents:
            agent = self.agents.get(agent_id)
            if not agent:
                continue
            previous = float(agent.performance_metrics.get("success_rate", 0.5))
            agent.performance_metrics["success_rate"] = (previous + confidence) / 2.0
            agent.last_active = datetime.now()

    async def _update_swarm_metrics(self) -> None:
        """Refresh lightweight aggregate swarm metrics."""
        total_agents = len(self.agents)
        active_agents = len([a for a in self.agents.values() if a.availability > 0.5])
        average_load = (
            statistics.mean([a.current_load for a in self.agents.values()])
            if self.agents
            else 0.0
        )
        self.swarm_metrics = {
            "total_agents": total_agents,
            "active_agents": active_agents,
            "average_load": average_load,
            "active_tasks": len(self.active_tasks),
            "updated_at": datetime.now().isoformat(),
        }

    async def _assess_swarm_health(self) -> Dict[str, Any]:
        """Provide a simple health signal for the collective."""
        if not self.agents:
            return {
                "status": "idle",
                "score": 0.7,
                "reason": "no_registered_agents",
            }

        overloaded_agents = len([a for a in self.agents.values() if a.current_load > 0.85])
        availability = statistics.mean([a.availability for a in self.agents.values()])
        load = statistics.mean([a.current_load for a in self.agents.values()])
        score = max(0.0, min(1.0, (availability * 0.6) + ((1.0 - load) * 0.4)))

        if score >= 0.8 and overloaded_agents == 0:
            status = "healthy"
        elif score >= 0.6:
            status = "degraded"
        else:
            status = "strained"

        return {
            "status": status,
            "score": score,
            "overloaded_agents": overloaded_agents,
        }

    def _get_role_distribution(self) -> Dict[str, int]:
        """Count agents by declared swarm role."""
        distribution: Dict[str, int] = {}
        for agent in self.agents.values():
            key = agent.role.value
            distribution[key] = distribution.get(key, 0) + 1
        return distribution

    def _get_capability_coverage(self) -> Dict[str, Any]:
        """Summarize capability coverage for registered agents."""
        coverage: Dict[str, int] = {}
        for agent in self.agents.values():
            for capability in agent.capabilities:
                coverage[capability] = coverage.get(capability, 0) + 1
        return {
            "total_unique_capabilities": len(coverage),
            "capability_frequency": coverage,
        }
