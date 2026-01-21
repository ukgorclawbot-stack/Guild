"""
Guild Task Director - Unified task lifecycle management
"""

import asyncio
from typing import Dict, Any, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from loguru import logger
from datetime import datetime, timezone
import json

from .communication_hub import CommunicationChannel, MessagePriority


class TaskStatus(Enum):
    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


@dataclass
class Task:
    """Enhanced task representation with full lifecycle tracking"""
    id: str
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    assignee: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    capabilities_required: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    claimed_at: Optional[str] = None
    completed_at: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    execution_history: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status.value,
            "priority": self.priority.value,
            "assignee": self.assignee,
            "dependencies": self.dependencies,
            "capabilities_required": self.capabilities_required,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "claimed_at": self.claimed_at,
            "completed_at": self.completed_at,
            "metadata": self.metadata,
            "execution_history": self.execution_history
        }


class TaskDirector:
    """
    Unified task lifecycle management system.
    
    Responsibilities:
    - Task creation, claiming, and completion
    - Dependency resolution and blocking
    - Task prioritization and routing
    - Integration with existing task board (Markdown)
    - Database synchronization
    - Task metrics and analytics
    """
    
    def __init__(self, config, guild_core):
        self.config = config
        self.guild_core = guild_core
        self._running = False
        
        # Task storage and indexing
        self._tasks: Dict[str, Task] = {}
        self._task_index_by_status: Dict[TaskStatus, Set[str]] = {
            status: set() for status in TaskStatus
        }
        self._task_index_by_assignee: Dict[str, Set[str]] = {}
        self._dependency_graph: Dict[str, Set[str]] = {}  # task_id -> dependents
        
        # Task board integration
        self.task_board_path = Path(config.task_board_path)
        
        # Synchronization
        self._sync_task: Optional[asyncio.Task] = None
        self._sync_interval = 30  # seconds
        
        logger.info("Task Director initialized")
    
    async def start(self) -> None:
        """Start the task director"""
        if self._running:
            return
            
        self._running = True
        
        # Load existing tasks
        await self._load_tasks()
        
        # Start synchronization
        self._sync_task = asyncio.create_task(self._sync_loop())
        
        # Subscribe to communication events
        self.guild_core.communication_hub.subscribe(
            CommunicationChannel.TASK_UPDATES,
            self._handle_task_event
        )
        
        logger.info("Task Director started")
    
    async def stop(self) -> None:
        """Stop the task director"""
        if not self._running:
            return
            
        self._running = False
        
        if self._sync_task:
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass
        
        # Save current state
        await self._save_tasks()
        
        logger.info("Task Director stopped")
    
    async def _load_tasks(self) -> None:
        """Load tasks from task board and database"""
        try:
            # Load from Markdown task board (existing format)
            if self.task_board_path.exists():
                await self._load_from_markdown()
            
            # Load from database if available
            if self.guild_core.hub and hasattr(self.guild_core.hub, 'db'):
                await self._load_from_database()
            
            logger.info(f"Loaded {len(self._tasks)} tasks")
            
        except Exception as e:
            logger.error(f"Failed to load tasks: {e}")
    
    async def _load_from_markdown(self) -> None:
        """Load tasks from existing Markdown task board"""
        try:
            # Use existing GuildManager parsing logic
            from core.guild_manager import GuildManager
            guild_manager = GuildManager(config=self.config)
            lines, tasks, status_map = guild_manager.parse_board()
            
            for task_data in tasks:
                task = Task(
                    id=task_data.get("id", ""),
                    title=task_data.get("title", ""),
                    description=task_data.get("description", ""),
                    status=TaskStatus(task_data.get("status", "queued").lower().replace(" ", "_")),
                    priority=TaskPriority(task_data.get("priority", "medium").lower()),
                    assignee=task_data.get("assignee") if task_data.get("assignee") != "-" else None,
                    dependencies=self._parse_dependencies(task_data.get("depends_on", "")),
                    created_at=task_data.get("created", ""),
                    updated_at=task_data.get("updated", "")
                )
                
                await self._add_task_internal(task)
                
        except Exception as e:
            logger.error(f"Failed to load from Markdown: {e}")
    
    async def _load_from_database(self) -> None:
        """Load tasks from database"""
        try:
            # Implementation depends on database schema
            # This would integrate with existing db_models.py Task model
            pass
        except Exception as e:
            logger.error(f"Failed to load from database: {e}")
    
    def _parse_dependencies(self, depends_on: str) -> List[str]:
        """Parse dependency string into list of task IDs"""
        if not depends_on or depends_on == "-":
            return []
        return [dep.strip() for dep in depends_on.split(",") if dep.strip()]
    
    async def _add_task_internal(self, task: Task) -> None:
        """Add task to internal storage and indexes"""
        self._tasks[task.id] = task
        
        # Update indexes
        self._task_index_by_status[task.status].add(task.id)
        
        if task.assignee:
            if task.assignee not in self._task_index_by_assignee:
                self._task_index_by_assignee[task.assignee] = set()
            self._task_index_by_assignee[task.assignee].add(task.id)
        
        # Update dependency graph
        for dep_id in task.dependencies:
            if dep_id not in self._dependency_graph:
                self._dependency_graph[dep_id] = set()
            self._dependency_graph[dep_id].add(task.id)
    
    async def create_task(self, title: str, description: str, 
                         priority: TaskPriority = TaskPriority.MEDIUM,
                         dependencies: List[str] = None,
                         capabilities_required: List[str] = None,
                         metadata: Dict[str, Any] = None) -> str:
        """Create a new task"""
        import uuid
        
        # Generate unique task ID
        task_id = f"AAS-{len(self._tasks) + 1:03d}"
        
        # Ensure unique ID
        while task_id in self._tasks:
            task_id = f"AAS-{len(self._tasks) + 1:03d}-{uuid.uuid4().hex[:4]}"
        
        task = Task(
            id=task_id,
            title=title,
            description=description,
            status=TaskStatus.QUEUED,
            priority=priority,
            dependencies=dependencies or [],
            capabilities_required=capabilities_required or [],
            metadata=metadata or {}
        )
        
        await self._add_task_internal(task)
        
        # Emit event
        await self.guild_core.communication_hub.emit_event(
            "task.created",
            {"task_id": task_id, "title": title, "priority": priority.value},
            CommunicationChannel.TASK_UPDATES,
            MessagePriority.NORMAL
        )
        
        logger.info(f"Created task {task_id}: {title}")
        return task_id
    
    async def claim_task(self, agent_id: str, task_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Claim a task for an agent"""
        try:
            if task_id:
                # Claim specific task
                if task_id not in self._tasks:
                    return None
                task = self._tasks[task_id]
            else:
                # Find next available task
                task = await self._find_next_claimable_task(agent_id)
                if not task:
                    return None
            
            # Check if task is claimable
            if not await self._is_task_claimable(task, agent_id):
                return None
            
            # Claim the task
            old_status = task.status
            task.status = TaskStatus.IN_PROGRESS
            task.assignee = agent_id
            task.claimed_at = datetime.now(timezone.utc).isoformat()
            task.updated_at = task.claimed_at
            
            # Update indexes
            self._task_index_by_status[old_status].discard(task.id)
            self._task_index_by_status[TaskStatus.IN_PROGRESS].add(task.id)
            
            if agent_id not in self._task_index_by_assignee:
                self._task_index_by_assignee[agent_id] = set()
            self._task_index_by_assignee[agent_id].add(task.id)
            
            # Add to execution history
            task.execution_history.append({
                "action": "claimed",
                "agent_id": agent_id,
                "timestamp": task.claimed_at
            })
            
            # Emit event
            await self.guild_core.communication_hub.emit_event(
                "task.claimed",
                {"task_id": task.id, "agent_id": agent_id, "title": task.title},
                CommunicationChannel.TASK_UPDATES,
                MessagePriority.HIGH
            )
            
            logger.info(f"Task {task.id} claimed by {agent_id}")
            return task.to_dict()
            
        except Exception as e:
            logger.error(f"Failed to claim task: {e}")
            return None
    
    async def _find_next_claimable_task(self, agent_id: str) -> Optional[Task]:
        """Find the next claimable task for an agent"""
        # Get agent capabilities
        agent_capabilities = await self._get_agent_capabilities(agent_id)
        
        # Get queued tasks sorted by priority
        queued_tasks = [
            self._tasks[task_id] 
            for task_id in self._task_index_by_status[TaskStatus.QUEUED]
        ]
        
        # Sort by priority (urgent first)
        priority_order = {
            TaskPriority.URGENT: 0,
            TaskPriority.HIGH: 1,
            TaskPriority.MEDIUM: 2,
            TaskPriority.LOW: 3
        }
        queued_tasks.sort(key=lambda t: priority_order[t.priority])
        
        # Find first claimable task
        for task in queued_tasks:
            if await self._is_task_claimable(task, agent_id, agent_capabilities):
                return task
        
        return None
    
    async def _is_task_claimable(self, task: Task, agent_id: str, 
                                agent_capabilities: List[str] = None) -> bool:
        """Check if a task can be claimed by an agent"""
        # Check if task is in correct status
        if task.status != TaskStatus.QUEUED:
            return False
        
        # Check dependencies
        if not await self._are_dependencies_met(task):
            return False
        
        # Check capabilities
        if agent_capabilities is None:
            agent_capabilities = await self._get_agent_capabilities(agent_id)
        
        if task.capabilities_required:
            if not all(cap in agent_capabilities for cap in task.capabilities_required):
                return False
        
        return True
    
    async def _are_dependencies_met(self, task: Task) -> bool:
        """Check if all task dependencies are completed"""
        for dep_id in task.dependencies:
            if dep_id not in self._tasks:
                continue  # Missing dependency treated as unmet
            
            dep_task = self._tasks[dep_id]
            if dep_task.status != TaskStatus.DONE:
                return False
        
        return True
    
    async def _get_agent_capabilities(self, agent_id: str) -> List[str]:
        """Get capabilities for an agent"""
        try:
            # Query agent coordinator for capabilities
            return await self.guild_core.agent_coordinator.get_agent_capabilities(agent_id)
        except Exception:
            return []  # Default to no specific capabilities
    
    async def complete_task(self, task_id: str, agent_id: str, result: Dict[str, Any]) -> bool:
        """Complete a task"""
        try:
            if task_id not in self._tasks:
                return False
            
            task = self._tasks[task_id]
            
            # Verify agent can complete this task
            if task.assignee != agent_id:
                logger.warning(f"Agent {agent_id} cannot complete task {task_id} assigned to {task.assignee}")
                return False
            
            # Update task
            old_status = task.status
            task.status = TaskStatus.DONE
            task.completed_at = datetime.now(timezone.utc).isoformat()
            task.updated_at = task.completed_at
            task.metadata.update(result)
            
            # Update indexes
            self._task_index_by_status[old_status].discard(task.id)
            self._task_index_by_status[TaskStatus.DONE].add(task.id)
            
            # Add to execution history
            task.execution_history.append({
                "action": "completed",
                "agent_id": agent_id,
                "timestamp": task.completed_at,
                "result": result
            })
            
            # Check for unblocked tasks
            await self._check_unblocked_tasks(task_id)
            
            # Emit event
            await self.guild_core.communication_hub.emit_event(
                "task.completed",
                {"task_id": task_id, "agent_id": agent_id, "title": task.title, "result": result},
                CommunicationChannel.TASK_UPDATES,
                MessagePriority.HIGH
            )
            
            logger.info(f"Task {task_id} completed by {agent_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to complete task {task_id}: {e}")
            return False
    
    async def _check_unblocked_tasks(self, completed_task_id: str) -> None:
        """Check for tasks that may now be unblocked"""
        if completed_task_id in self._dependency_graph:
            dependent_task_ids = self._dependency_graph[completed_task_id]
            
            for dep_task_id in dependent_task_ids:
                if dep_task_id in self._tasks:
                    dep_task = self._tasks[dep_task_id]
                    if (dep_task.status == TaskStatus.BLOCKED and 
                        await self._are_dependencies_met(dep_task)):
                        
                        # Unblock task
                        self._task_index_by_status[TaskStatus.BLOCKED].discard(dep_task_id)
                        dep_task.status = TaskStatus.QUEUED
                        self._task_index_by_status[TaskStatus.QUEUED].add(dep_task_id)
                        dep_task.updated_at = datetime.now(timezone.utc).isoformat()
                        
                        # Emit event
                        await self.guild_core.communication_hub.emit_event(
                            "task.unblocked",
                            {"task_id": dep_task_id, "title": dep_task.title},
                            CommunicationChannel.TASK_UPDATES,
                            MessagePriority.NORMAL
                        )
                        
                        logger.info(f"Task {dep_task_id} unblocked")
    
    async def get_active_count(self) -> int:
        """Get count of active (in progress) tasks"""
        return len(self._task_index_by_status[TaskStatus.IN_PROGRESS])
    
    async def get_health(self) -> Dict[str, Any]:
        """Get health status of task director"""
        return {
            "status": "healthy" if self._running else "stopped",
            "total_tasks": len(self._tasks),
            "by_status": {
                status.value: len(task_ids) 
                for status, task_ids in self._task_index_by_status.items()
            },
            "active_agents": len(self._task_index_by_assignee),
            "dependency_graph_size": len(self._dependency_graph)
        }
    
    async def _handle_task_event(self, message) -> None:
        """Handle task-related events from communication hub"""
        try:
            event_type = message.event_type
            data = message.payload
            
            if event_type == "task.priority_changed":
                await self._handle_priority_change(data)
            elif event_type == "task.dependency_added":
                await self._handle_dependency_change(data)
            # Add more event handlers as needed
                
        except Exception as e:
            logger.error(f"Failed to handle task event: {e}")
    
    async def _sync_loop(self) -> None:
        """Periodic synchronization with external systems"""
        while self._running:
            try:
                await self._sync_with_markdown()
                await self._sync_with_database()
                await asyncio.sleep(self._sync_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Sync error: {e}")
                await asyncio.sleep(5)
    
    async def _sync_with_markdown(self) -> None:
        """Sync tasks with Markdown task board"""
        # Implementation to keep Markdown board updated
        pass
    
    async def _sync_with_database(self) -> None:
        """Sync tasks with database"""
        # Implementation to sync with database
        pass
    
    async def _save_tasks(self) -> None:
        """Save current task state"""
        try:
            # Save to JSON for persistence
            state_file = Path(self.config.artifact_dir) / "task_director_state.json"
            state_file.parent.mkdir(parents=True, exist_ok=True)
            
            state = {
                "tasks": {task_id: task.to_dict() for task_id, task in self._tasks.items()},
                "last_updated": datetime.now(timezone.utc).isoformat()
            }
            
            with open(state_file, 'w') as f:
                json.dump(state, f, indent=2)
                
            logger.debug("Task state saved")
            
        except Exception as e:
            logger.error(f"Failed to save task state: {e}")