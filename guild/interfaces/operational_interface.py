"""
Operational Interface for Guild System

This provides a clean, efficient interface for the hub, developers, and AI agents
to interact with the Guild system without getting lost in mystical complexity.

The interface abstracts away the fantasy elements while preserving the enhanced
functionality and engagement features.
"""

import asyncio
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass
from enum import Enum
from loguru import logger
from datetime import datetime, timezone

# Import core systems
from ..core import GuildCore
from ..advanced.resource_aware_model_manager import ResourceAwareModelManager
from ..advanced.mystical_guild import MysticalGuild, MagicalElement, SpellType, MagicalRank


class TaskPriority(Enum):
    """Simple task priority levels"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"
    CRITICAL = "critical"


class AgentCapability(Enum):
    """Agent capability types"""
    CODE_GENERATION = "code_generation"
    CODE_REVIEW = "code_review"
    TESTING = "testing"
    DEBUGGING = "debugging"
    OPTIMIZATION = "optimization"
    DOCUMENTATION = "documentation"
    ANALYSIS = "analysis"
    RESEARCH = "research"


@dataclass
class SimpleTask:
    """Simplified task representation"""
    id: str
    title: str
    description: str
    priority: TaskPriority = TaskPriority.NORMAL
    assigned_agent: Optional[str] = None
    status: str = "pending"
    created_at: str = ""
    completed_at: Optional[str] = None
    estimated_duration: int = 60  # minutes
    required_capabilities: List[AgentCapability] = None
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()
        if self.required_capabilities is None:
            self.required_capabilities = []


@dataclass
class SimpleAgent:
    """Simplified agent representation"""
    id: str
    name: str
    capabilities: List[AgentCapability]
    current_load: float = 0.0  # 0.0 to 1.0
    performance_rating: float = 0.8  # 0.0 to 1.0
    specialization: Optional[str] = None
    available: bool = True


class GuildOperationalInterface:
    """
    Operational interface for efficient Guild system usage.
    
    This interface provides:
    - Simple task creation and management
    - Intelligent agent assignment
    - Resource-aware routing
    - Performance tracking
    - Clean API for hub/dev/AI integration
    
    The mystical elements run in the background to enhance engagement
    without complicating the operational workflow.
    """
    
    def __init__(self, enable_mystical_features: bool = True):
        # Core systems
        self.guild_core = GuildCore()
        self.resource_manager = ResourceAwareModelManager()
        
        # Optional mystical enhancement
        self.mystical_guild = MysticalGuild() if enable_mystical_features else None
        self.mystical_enabled = enable_mystical_features
        
        # Operational state
        self.tasks: Dict[str, SimpleTask] = {}
        self.agents: Dict[str, SimpleAgent] = {}
        self.task_queue: List[str] = []
        
        # Performance tracking
        self.completion_stats: Dict[str, Any] = {
            "total_completed": 0,
            "average_completion_time": 0.0,
            "success_rate": 1.0,
            "agent_performance": {}
        }
        
        # Background processes
        self._running = False
        self.task_processor: Optional[asyncio.Task] = None
        
        logger.info("🎯 Guild Operational Interface initialized")
    
    async def start(self):
        """Start the operational interface"""
        if self._running:
            return
        
        self._running = True
        
        # Start core systems
        await self.guild_core.start()
        await self.resource_manager.start()
        
        # Start mystical enhancement if enabled
        if self.mystical_guild:
            await self.mystical_guild.start()
            logger.info("✨ Mystical enhancements active (background)")
        
        # Start task processing
        self.task_processor = asyncio.create_task(self._process_task_queue())
        
        logger.info("🚀 Guild Operational Interface started")
    
    async def stop(self):
        """Stop the operational interface"""
        if not self._running:
            return
        
        self._running = False
        
        # Stop task processing
        if self.task_processor:
            self.task_processor.cancel()
            try:
                await self.task_processor
            except asyncio.CancelledError:
                pass
        
        # Stop systems
        if self.mystical_guild:
            await self.mystical_guild.stop()
        
        await self.resource_manager.stop()
        await self.guild_core.stop()
        
        logger.info("✅ Guild Operational Interface stopped")
    
    # === TASK MANAGEMENT ===
    
    async def create_task(self, title: str, description: str, 
                         priority: TaskPriority = TaskPriority.NORMAL,
                         required_capabilities: List[AgentCapability] = None,
                         estimated_duration: int = 60) -> str:
        """Create a new task"""
        
        task_id = f"task_{len(self.tasks) + 1:04d}"
        
        task = SimpleTask(
            id=task_id,
            title=title,
            description=description,
            priority=priority,
            required_capabilities=required_capabilities or [],
            estimated_duration=estimated_duration
        )
        
        self.tasks[task_id] = task
        self.task_queue.append(task_id)
        
        # Sort queue by priority
        self._sort_task_queue()
        
        # Mystical enhancement: Convert to quest if enabled
        if self.mystical_guild:
            await self._enhance_task_mystically(task_id)
        
        logger.info(f"📝 Task created: {title} (ID: {task_id})")
        return task_id
    
    def _sort_task_queue(self):
        """Sort task queue by priority"""
        priority_order = {
            TaskPriority.CRITICAL: 0,
            TaskPriority.URGENT: 1,
            TaskPriority.HIGH: 2,
            TaskPriority.NORMAL: 3,
            TaskPriority.LOW: 4
        }
        
        self.task_queue.sort(key=lambda tid: priority_order.get(
            self.tasks[tid].priority, 3
        ))
    
    async def _enhance_task_mystically(self, task_id: str):
        """Enhance task with mystical elements (background)"""
        if not self.mystical_guild:
            return
        
        task = self.tasks[task_id]
        
        # Convert capabilities to magical elements
        capability_elements = {
            AgentCapability.CODE_GENERATION: MagicalElement.CODE,
            AgentCapability.OPTIMIZATION: MagicalElement.FIRE,
            AgentCapability.DEBUGGING: MagicalElement.WATER,
            AgentCapability.TESTING: MagicalElement.EARTH,
            AgentCapability.ANALYSIS: MagicalElement.AIR
        }
        
        # Apply mystical enhancement based on task type
        if any(cap in task.required_capabilities for cap in [AgentCapability.OPTIMIZATION]):
            # Performance-critical task gets acceleration spell
            if self.mystical_guild.magical_agents:
                agent_id = list(self.mystical_guild.magical_agents.keys())[0]
                await self.mystical_guild.enchant_task(task_id, SpellType.ACCELERATION, agent_id)
    
    async def get_task(self, task_id: str) -> Optional[SimpleTask]:
        """Get task by ID"""
        return self.tasks.get(task_id)
    
    async def update_task_status(self, task_id: str, status: str, 
                               completion_notes: str = "") -> bool:
        """Update task status"""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        old_status = task.status
        task.status = status
        
        if status == "completed":
            task.completed_at = datetime.now(timezone.utc).isoformat()
            await self._record_task_completion(task_id)
        
        logger.info(f"📊 Task {task_id} status: {old_status} → {status}")
        return True
    
    async def _record_task_completion(self, task_id: str):
        """Record task completion for performance tracking"""
        task = self.tasks[task_id]
        
        # Update completion stats
        self.completion_stats["total_completed"] += 1
        
        # Calculate completion time
        if task.completed_at and task.created_at:
            start_time = datetime.fromisoformat(task.created_at.replace('Z', '+00:00'))
            end_time = datetime.fromisoformat(task.completed_at.replace('Z', '+00:00'))
            completion_time = (end_time - start_time).total_seconds() / 60.0  # minutes
            
            # Update average
            total = self.completion_stats["total_completed"]
            current_avg = self.completion_stats["average_completion_time"]
            self.completion_stats["average_completion_time"] = (
                (current_avg * (total - 1) + completion_time) / total
            )
        
        # Update agent performance if assigned
        if task.assigned_agent:
            agent_stats = self.completion_stats["agent_performance"].get(
                task.assigned_agent, {"completed": 0, "avg_time": 0.0}
            )
            agent_stats["completed"] += 1
            self.completion_stats["agent_performance"][task.assigned_agent] = agent_stats
    
    # === AGENT MANAGEMENT ===
    
    async def register_agent(self, name: str, capabilities: List[AgentCapability],
                           specialization: str = None) -> str:
        """Register a new agent"""
        
        agent_id = f"agent_{len(self.agents) + 1:04d}"
        
        agent = SimpleAgent(
            id=agent_id,
            name=name,
            capabilities=capabilities,
            specialization=specialization
        )
        
        self.agents[agent_id] = agent
        
        # Mystical enhancement: Create magical agent if enabled
        if self.mystical_guild:
            await self._create_mystical_agent(agent_id, capabilities)
        
        logger.info(f"👤 Agent registered: {name} (ID: {agent_id})")
        return agent_id
    
    async def _create_mystical_agent(self, agent_id: str, capabilities: List[AgentCapability]):
        """Create corresponding mystical agent (background)"""
        if not self.mystical_guild:
            return
        
        agent = self.agents[agent_id]
        
        # Map capabilities to magical elements
        element_mapping = {
            AgentCapability.CODE_GENERATION: MagicalElement.CODE,
            AgentCapability.OPTIMIZATION: MagicalElement.FIRE,
            AgentCapability.DEBUGGING: MagicalElement.WATER,
            AgentCapability.TESTING: MagicalElement.EARTH,
            AgentCapability.ANALYSIS: MagicalElement.AIR
        }
        
        # Choose primary element based on capabilities
        primary_element = MagicalElement.CODE  # default
        for capability in capabilities:
            if capability in element_mapping:
                primary_element = element_mapping[capability]
                break
        
        # Create mystical agent
        mystical_agent_id = await self.mystical_guild.create_magical_agent(
            agent.name, primary_element, MagicalRank.ADEPT
        )
        
        # Store mapping
        agent.mystical_id = mystical_agent_id
    
    async def get_available_agents(self, required_capabilities: List[AgentCapability] = None) -> List[SimpleAgent]:
        """Get available agents, optionally filtered by capabilities"""
        
        available = [agent for agent in self.agents.values() if agent.available]
        
        if required_capabilities:
            # Filter by capability match
            filtered = []
            for agent in available:
                if any(cap in agent.capabilities for cap in required_capabilities):
                    filtered.append(agent)
            available = filtered
        
        # Sort by current load and performance
        available.sort(key=lambda a: (a.current_load, -a.performance_rating))
        
        return available
    
    async def assign_task_to_agent(self, task_id: str, agent_id: str) -> bool:
        """Assign a task to a specific agent"""
        
        if task_id not in self.tasks or agent_id not in self.agents:
            return False
        
        task = self.tasks[task_id]
        agent = self.agents[agent_id]
        
        if not agent.available:
            logger.warning(f"Agent {agent.name} is not available")
            return False
        
        # Assign task
        task.assigned_agent = agent_id
        task.status = "assigned"
        
        # Update agent load (simplified)
        estimated_load = min(0.8, task.estimated_duration / 120.0)  # 2 hours = 0.8 load
        agent.current_load = min(1.0, agent.current_load + estimated_load)
        
        logger.info(f"🎯 Task {task_id} assigned to {agent.name}")
        return True
    
    # === INTELLIGENT ROUTING ===
    
    async def auto_assign_task(self, task_id: str) -> bool:
        """Automatically assign task to best available agent"""
        
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        
        # Get suitable agents
        available_agents = await self.get_available_agents(task.required_capabilities)
        
        if not available_agents:
            logger.warning(f"No available agents for task {task_id}")
            return False
        
        # Use resource-aware routing for model selection
        best_agent = await self._select_best_agent(task, available_agents)
        
        if best_agent:
            return await self.assign_task_to_agent(task_id, best_agent.id)
        
        return False
    
    async def _select_best_agent(self, task: SimpleTask, agents: List[SimpleAgent]) -> Optional[SimpleAgent]:
        """Select the best agent for a task using intelligent routing"""
        
        # Check system resources for local vs remote preference
        resource_status = await self.resource_manager.get_resource_status()
        prefer_local = (
            resource_status["cpu_usage"] < 70 and 
            resource_status["memory_usage"] < 75
        )
        
        # Score agents based on multiple factors
        scored_agents = []
        for agent in agents:
            score = 0.0
            
            # Capability match score
            capability_match = len(set(task.required_capabilities) & set(agent.capabilities))
            score += capability_match * 10
            
            # Performance rating
            score += agent.performance_rating * 5
            
            # Load penalty
            score -= agent.current_load * 3
            
            # Specialization bonus
            if agent.specialization and any(
                cap.value in agent.specialization.lower() 
                for cap in task.required_capabilities
            ):
                score += 5
            
            # Resource preference (local agents get bonus if resources available)
            if prefer_local and "local" in agent.name.lower():
                score += 2
            
            scored_agents.append((score, agent))
        
        # Return highest scoring agent
        if scored_agents:
            scored_agents.sort(key=lambda x: x[0], reverse=True)
            return scored_agents[0][1]
        
        return None
    
    # === TASK PROCESSING ===
    
    async def _process_task_queue(self):
        """Process the task queue continuously"""
        while self._running:
            try:
                if self.task_queue:
                    # Process next task
                    task_id = self.task_queue[0]
                    task = self.tasks.get(task_id)
                    
                    if task and task.status == "pending":
                        # Try to auto-assign
                        assigned = await self.auto_assign_task(task_id)
                        if assigned:
                            self.task_queue.pop(0)  # Remove from queue
                        else:
                            # Move to end of queue if can't assign
                            self.task_queue.append(self.task_queue.pop(0))
                
                await asyncio.sleep(5)  # Check every 5 seconds
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Task processing error: {e}")
                await asyncio.sleep(10)
    
    # === STATUS AND MONITORING ===
    
    async def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        
        # Basic stats
        total_tasks = len(self.tasks)
        pending_tasks = len([t for t in self.tasks.values() if t.status == "pending"])
        active_tasks = len([t for t in self.tasks.values() if t.status in ["assigned", "in_progress"]])
        completed_tasks = len([t for t in self.tasks.values() if t.status == "completed"])
        
        # Agent stats
        total_agents = len(self.agents)
        available_agents = len([a for a in self.agents.values() if a.available])
        busy_agents = total_agents - available_agents
        
        # Resource status
        resource_status = await self.resource_manager.get_resource_status()
        
        status = {
            "system_running": self._running,
            "mystical_features_enabled": self.mystical_enabled,
            
            # Task statistics
            "tasks": {
                "total": total_tasks,
                "pending": pending_tasks,
                "active": active_tasks,
                "completed": completed_tasks,
                "queue_length": len(self.task_queue)
            },
            
            # Agent statistics
            "agents": {
                "total": total_agents,
                "available": available_agents,
                "busy": busy_agents
            },
            
            # Performance statistics
            "performance": self.completion_stats,
            
            # Resource status
            "resources": resource_status,
            
            # Mystical status (if enabled)
            "mystical_status": None
        }
        
        # Add mystical status if enabled
        if self.mystical_guild:
            mystical_status = self.mystical_guild.get_mystical_status()
            status["mystical_status"] = {
                "magical_agents": mystical_status["magical_agents"],
                "guild_mana_pool": mystical_status["guild_mana_pool"],
                "active_spells": len(mystical_status.get("enchanted_tasks", {})),
                "digital_dragons": mystical_status["digital_dragons"]
            }
        
        return status
    
    async def get_task_recommendations(self, agent_id: str) -> List[str]:
        """Get task recommendations for a specific agent"""
        
        if agent_id not in self.agents:
            return []
        
        agent = self.agents[agent_id]
        
        # Find tasks that match agent capabilities
        suitable_tasks = []
        for task_id, task in self.tasks.items():
            if (task.status == "pending" and 
                any(cap in agent.capabilities for cap in task.required_capabilities)):
                suitable_tasks.append(task_id)
        
        # Sort by priority and estimated duration
        suitable_tasks.sort(key=lambda tid: (
            self.tasks[tid].priority.value,
            self.tasks[tid].estimated_duration
        ))
        
        return suitable_tasks[:5]  # Return top 5 recommendations
    
    # === SIMPLE API METHODS FOR EXTERNAL INTEGRATION ===
    
    async def submit_work_request(self, title: str, description: str, 
                                priority: str = "normal", 
                                capabilities: List[str] = None,
                                estimated_minutes: int = 60) -> Dict[str, Any]:
        """Simple API for submitting work requests"""
        
        # Convert string priority to enum
        priority_map = {
            "low": TaskPriority.LOW,
            "normal": TaskPriority.NORMAL,
            "high": TaskPriority.HIGH,
            "urgent": TaskPriority.URGENT,
            "critical": TaskPriority.CRITICAL
        }
        
        task_priority = priority_map.get(priority.lower(), TaskPriority.NORMAL)
        
        # Convert string capabilities to enums
        capability_map = {
            "code": AgentCapability.CODE_GENERATION,
            "review": AgentCapability.CODE_REVIEW,
            "test": AgentCapability.TESTING,
            "debug": AgentCapability.DEBUGGING,
            "optimize": AgentCapability.OPTIMIZATION,
            "docs": AgentCapability.DOCUMENTATION,
            "analyze": AgentCapability.ANALYSIS,
            "research": AgentCapability.RESEARCH
        }
        
        required_caps = []
        if capabilities:
            for cap in capabilities:
                if cap.lower() in capability_map:
                    required_caps.append(capability_map[cap.lower()])
        
        # Create task
        task_id = await self.create_task(
            title=title,
            description=description,
            priority=task_priority,
            required_capabilities=required_caps,
            estimated_duration=estimated_minutes
        )
        
        return {
            "task_id": task_id,
            "status": "created",
            "estimated_completion": f"{estimated_minutes} minutes",
            "queue_position": len(self.task_queue)
        }
    
    async def check_work_status(self, task_id: str) -> Dict[str, Any]:
        """Simple API for checking work status"""
        
        task = await self.get_task(task_id)
        if not task:
            return {"error": "Task not found"}
        
        result = {
            "task_id": task_id,
            "title": task.title,
            "status": task.status,
            "created_at": task.created_at,
            "assigned_agent": task.assigned_agent
        }
        
        if task.completed_at:
            result["completed_at"] = task.completed_at
        
        if task.assigned_agent and task.assigned_agent in self.agents:
            agent = self.agents[task.assigned_agent]
            result["agent_name"] = agent.name
        
        return result


# Convenience function for easy initialization
async def create_operational_guild(enable_mystical: bool = True) -> GuildOperationalInterface:
    """Create and start an operational guild interface"""
    
    guild = GuildOperationalInterface(enable_mystical_features=enable_mystical)
    await guild.start()
    
    # Register some default agents
    await guild.register_agent(
        "Code Generator AI", 
        [AgentCapability.CODE_GENERATION, AgentCapability.DOCUMENTATION],
        "Python and JavaScript development"
    )
    
    await guild.register_agent(
        "Debug Specialist AI",
        [AgentCapability.DEBUGGING, AgentCapability.TESTING, AgentCapability.ANALYSIS],
        "Error detection and resolution"
    )
    
    await guild.register_agent(
        "Performance Optimizer AI",
        [AgentCapability.OPTIMIZATION, AgentCapability.ANALYSIS],
        "Performance tuning and optimization"
    )
    
    logger.info("🎯 Operational Guild ready for use")
    return guild