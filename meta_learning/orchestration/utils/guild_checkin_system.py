#!/usr/bin/env python3
"""
Guild Check-In System

This module provides a comprehensive check-in system for agents to coordinate
work through the Guild Master Task Registry, preventing task conflicts and
ensuring proper coordination.
"""

import os
import time
import json
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum


class TaskStatus(Enum):
    """Task status enumeration"""

    AVAILABLE = "available"
    ASSIGNED = "assigned"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    PAUSED = "paused"


class AgentStatus(Enum):
    """Agent status enumeration"""

    ACTIVE = "active"
    AVAILABLE = "available"
    COMPLETED = "completed"
    OFFLINE = "offline"


@dataclass
class TaskInfo:
    """Task information structure"""

    task_id: str
    title: str
    status: TaskStatus
    assigned_agent: Optional[str] = None
    priority: int = 1
    dependencies: List[str] = field(default_factory=list)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    description: str = ""
    codex_file: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "task_id": self.task_id,
            "title": self.title,
            "status": self.status.value,
            "assigned_agent": self.assigned_agent,
            "priority": self.priority,
            "dependencies": self.dependencies,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "description": self.description,
            "codex_file": self.codex_file,
        }


@dataclass
class AgentInfo:
    """Agent information structure"""

    agent_id: str
    status: AgentStatus
    current_task: Optional[str] = None
    started_at: Optional[float] = None
    last_update: float = field(default_factory=time.time)
    completed_tasks: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "agent_id": self.agent_id,
            "status": self.status.value,
            "current_task": self.current_task,
            "started_at": self.started_at,
            "last_update": self.last_update,
            "completed_tasks": self.completed_tasks,
        }


class GuildCheckInSystem:
    """Guild check-in and coordination system"""

    def __init__(self, guild_registry_path: str = None):
        if guild_registry_path is None:
            guild_registry_path = (
                ".kiro/specs/meta-learning-architecture/GUILD_MASTER_TASK_REGISTRY.md"
            )

        self.guild_registry_path = guild_registry_path
        self.state_file_path = ".kiro/specs/meta-learning-architecture/guild_state.json"

        # Load current state
        self.tasks: Dict[str, TaskInfo] = {}
        self.agents: Dict[str, AgentInfo] = {}

        self._load_state()
        self._initialize_default_tasks()
        self._refresh_task_statuses(save=True)

        print("🏰 Guild Check-In System initialized")
        print(f"📋 Loaded {len(self.tasks)} tasks, {len(self.agents)} agents")

    def _refresh_task_statuses(self, save: bool = False) -> bool:
        """Sync task availability based on dependency completion."""

        changed = False
        for task in self.tasks.values():
            if task.status in (
                TaskStatus.COMPLETED,
                TaskStatus.ASSIGNED,
                TaskStatus.PAUSED,
            ):
                continue

            if not task.dependencies:
                desired_status = TaskStatus.AVAILABLE
            else:
                deps_met = all(
                    dep_id in self.tasks
                    and self.tasks[dep_id].status == TaskStatus.COMPLETED
                    for dep_id in task.dependencies
                )
                desired_status = (
                    TaskStatus.AVAILABLE if deps_met else TaskStatus.BLOCKED
                )

            if task.status != desired_status:
                task.status = desired_status
                changed = True

        if changed and save:
            self._save_state()

        return changed

    def _load_state(self):
        """Load Guild state from file"""

        try:
            if os.path.exists(self.state_file_path):
                with open(self.state_file_path, "r") as f:
                    state_data = json.load(f)

                # Load tasks
                for task_data in state_data.get("tasks", []):
                    task = TaskInfo(
                        task_id=task_data["task_id"],
                        title=task_data["title"],
                        status=TaskStatus(task_data["status"]),
                        assigned_agent=task_data.get("assigned_agent"),
                        priority=task_data.get("priority", 1),
                        dependencies=task_data.get("dependencies", []),
                        started_at=task_data.get("started_at"),
                        completed_at=task_data.get("completed_at"),
                        description=task_data.get("description", ""),
                        codex_file=task_data.get("codex_file"),
                    )
                    self.tasks[task.task_id] = task

                # Load agents
                for agent_data in state_data.get("agents", []):
                    agent = AgentInfo(
                        agent_id=agent_data["agent_id"],
                        status=AgentStatus(agent_data["status"]),
                        current_task=agent_data.get("current_task"),
                        started_at=agent_data.get("started_at"),
                        last_update=agent_data.get("last_update", time.time()),
                        completed_tasks=agent_data.get("completed_tasks", []),
                    )
                    self.agents[agent.agent_id] = agent

                print("📂 Guild state loaded from file")

        except Exception as e:
            print(f"⚠️ Failed to load Guild state: {e}")

    def _save_state(self):
        """Save Guild state to file"""

        try:
            state_data = {
                "tasks": [task.to_dict() for task in self.tasks.values()],
                "agents": [agent.to_dict() for agent in self.agents.values()],
                "last_updated": time.time(),
            }

            os.makedirs(os.path.dirname(self.state_file_path), exist_ok=True)

            with open(self.state_file_path, "w") as f:
                json.dump(state_data, f, indent=2)

            print("💾 Guild state saved")

        except Exception as e:
            print(f"❌ Failed to save Guild state: {e}")

    def _initialize_default_tasks(self):
        """Initialize default tasks if none exist"""

        if not self.tasks:
            default_tasks = [
                TaskInfo(
                    "12.1",
                    "PluginDiscoveryEngine",
                    TaskStatus.COMPLETED,
                    description="PluginDiscoveryEngine with Zyte + Mimic integration",
                    priority=1,
                ),
                TaskInfo(
                    "12.2",
                    "CapabilitySynthesisEngine",
                    TaskStatus.AVAILABLE,
                    description="Revolutionary capability fusion engine",
                    priority=1,
                    dependencies=["12.1"],
                    codex_file="codex_task_12_core_orchestration_engine.md",
                ),
                TaskInfo(
                    "12.3",
                    "PluginCommunicationHub",
                    TaskStatus.AVAILABLE,
                    description="Inter-plugin communication and coordination",
                    priority=1,
                    dependencies=["12.2"],
                ),
                TaskInfo(
                    "12.4",
                    "EvolutionController Integration",
                    TaskStatus.AVAILABLE,
                    description="Integrate evolution controller with orchestration",
                    priority=1,
                    dependencies=["12.3"],
                ),
                TaskInfo(
                    "13.1",
                    "Advanced Integration Patterns",
                    TaskStatus.AVAILABLE,
                    description="Sophisticated plugin integration strategies",
                    priority=1,
                    dependencies=["12.4"],
                    codex_file="codex_task_13_enhanced_plugin_integration.md",
                ),
                TaskInfo(
                    "6.1",
                    "Capability Discovery Data Models",
                    TaskStatus.AVAILABLE,
                    description="Foundation for capability fusion",
                    priority=2,
                    codex_file="codex_task_6_1_data_models.md",
                ),
                TaskInfo(
                    "8.1",
                    "Recursive Meta-Optimizer",
                    TaskStatus.AVAILABLE,
                    description="Genuine recursive self-improvement",
                    priority=2,
                    codex_file="codex_task_8_1_recursive_meta_optimizer.md",
                ),
            ]

            for task in default_tasks:
                self.tasks[task.task_id] = task

            self._save_state()
            print("🎯 Initialized default task set")

    def agent_check_in(self, agent_id: str) -> Dict[str, Any]:
        """Agent check-in process"""

        print(f"🏰 Agent check-in: {agent_id}")

        # Register or update agent
        if agent_id not in self.agents:
            self.agents[agent_id] = AgentInfo(
                agent_id=agent_id, status=AgentStatus.AVAILABLE
            )
            print(f"📝 Registered new agent: {agent_id}")
        else:
            self.agents[agent_id].last_update = time.time()
            print(f"🔄 Updated existing agent: {agent_id}")

        # Get available tasks
        available_tasks = self.get_available_tasks()

        # Get agent's current status
        agent = self.agents[agent_id]

        check_in_info = {
            "agent_id": agent_id,
            "agent_status": agent.status.value,
            "current_task": agent.current_task,
            "available_tasks": [task.to_dict() for task in available_tasks],
            "total_tasks": len(self.tasks),
            "completed_tasks": len(
                [t for t in self.tasks.values() if t.status == TaskStatus.COMPLETED]
            ),
            "active_agents": len(
                [a for a in self.agents.values() if a.status == AgentStatus.ACTIVE]
            ),
            "guild_message": self._get_guild_message(agent_id),
        }

        self._save_state()
        return check_in_info

    def assign_task(self, agent_id: str, task_id: str) -> Tuple[bool, str]:
        """Assign a task to an agent"""

        print(f"📋 Task assignment request: {task_id} → {agent_id}")
        self._refresh_task_statuses(save=True)

        # Validate agent exists
        if agent_id not in self.agents:
            return False, f"Agent {agent_id} not registered. Please check in first."

        # Validate task exists
        if task_id not in self.tasks:
            return False, f"Task {task_id} not found."

        task = self.tasks[task_id]
        agent = self.agents[agent_id]

        # Check if task is available
        if task.status != TaskStatus.AVAILABLE:
            return (
                False,
                f"Task {task_id} is not available (status: {task.status.value})",
            )

        # Check dependencies
        for dep_id in task.dependencies:
            if dep_id in self.tasks:
                dep_task = self.tasks[dep_id]
                if dep_task.status != TaskStatus.COMPLETED:
                    return (
                        False,
                        f"Task {task_id} depends on {dep_id} which is not completed",
                    )

        # Check if agent is already working on something
        if agent.status == AgentStatus.ACTIVE and agent.current_task:
            return False, f"Agent {agent_id} is already working on {agent.current_task}"

        # Assign the task
        task.status = TaskStatus.ASSIGNED
        task.assigned_agent = agent_id
        task.started_at = time.time()

        agent.status = AgentStatus.ACTIVE
        agent.current_task = task_id
        agent.started_at = time.time()
        agent.last_update = time.time()

        self._save_state()

        print(f"✅ Task {task_id} assigned to {agent_id}")
        return True, f"Task {task_id} successfully assigned to {agent_id}"

    def complete_task(self, agent_id: str, task_id: str) -> Tuple[bool, str]:
        """Mark a task as completed"""

        print(f"🎯 Task completion: {task_id} by {agent_id}")

        # Validate
        if agent_id not in self.agents:
            return False, f"Agent {agent_id} not registered"

        if task_id not in self.tasks:
            return False, f"Task {task_id} not found"

        task = self.tasks[task_id]
        agent = self.agents[agent_id]

        # Check if agent is assigned to this task
        if task.assigned_agent != agent_id:
            return False, f"Task {task_id} is not assigned to {agent_id}"

        # Complete the task
        task.status = TaskStatus.COMPLETED
        task.completed_at = time.time()

        # Update agent
        agent.status = AgentStatus.AVAILABLE
        agent.completed_tasks.append(task_id)
        agent.current_task = None
        agent.last_update = time.time()

        self._refresh_task_statuses()
        self._save_state()

        print(f"🎉 Task {task_id} completed by {agent_id}")
        return True, f"Task {task_id} marked as completed"

    def get_available_tasks(self, priority_filter: int = None) -> List[TaskInfo]:
        """Get list of available tasks"""

        changed = self._refresh_task_statuses()
        if changed:
            self._save_state()

        available = []

        for task in self.tasks.values():
            if task.status != TaskStatus.AVAILABLE:
                continue

            # Check dependencies
            dependencies_met = True
            for dep_id in task.dependencies:
                if dep_id in self.tasks:
                    dep_task = self.tasks[dep_id]
                    if dep_task.status != TaskStatus.COMPLETED:
                        dependencies_met = False
                        break

            if not dependencies_met:
                continue

            # Apply priority filter
            if priority_filter is not None and task.priority != priority_filter:
                continue

            available.append(task)

        # Sort by priority (lower number = higher priority)
        available.sort(key=lambda t: (t.priority, t.task_id))

        return available

    def get_guild_status(self) -> Dict[str, Any]:
        """Get overall Guild status"""

        task_counts = {
            "available": len(
                [t for t in self.tasks.values() if t.status == TaskStatus.AVAILABLE]
            ),
            "assigned": len(
                [t for t in self.tasks.values() if t.status == TaskStatus.ASSIGNED]
            ),
            "completed": len(
                [t for t in self.tasks.values() if t.status == TaskStatus.COMPLETED]
            ),
            "blocked": len(
                [t for t in self.tasks.values() if t.status == TaskStatus.BLOCKED]
            ),
            "total": len(self.tasks),
        }

        agent_counts = {
            "active": len(
                [a for a in self.agents.values() if a.status == AgentStatus.ACTIVE]
            ),
            "available": len(
                [a for a in self.agents.values() if a.status == AgentStatus.AVAILABLE]
            ),
            "total": len(self.agents),
        }

        # Calculate progress
        progress_percent = (
            (task_counts["completed"] / task_counts["total"] * 100)
            if task_counts["total"] > 0
            else 0
        )

        return {
            "task_counts": task_counts,
            "agent_counts": agent_counts,
            "progress_percent": progress_percent,
            "available_tasks": [t.to_dict() for t in self.get_available_tasks()],
            "active_assignments": [
                {
                    "agent_id": t.assigned_agent,
                    "task_id": t.task_id,
                    "task_title": t.title,
                    "started_at": t.started_at,
                }
                for t in self.tasks.values()
                if t.status == TaskStatus.ASSIGNED
            ],
        }

    def _get_guild_message(self, agent_id: str) -> str:
        """Get personalized Guild message for agent"""

        agent = self.agents.get(agent_id)
        if not agent:
            return "Welcome to the Guild! Please check in to get started."

        available_count = len(self.get_available_tasks())

        if agent.status == AgentStatus.ACTIVE:
            return f"You are currently working on {agent.current_task}. Focus and complete it before taking new tasks."
        elif available_count == 0:
            return "No tasks currently available. All tasks are either assigned or blocked by dependencies."
        elif available_count == 1:
            return f"There is 1 task available for assignment. Check the available_tasks list."
        else:
            return f"There are {available_count} tasks available for assignment. Choose based on priority and your expertise."


# Convenience functions for easy integration
def guild_check_in(agent_id: str) -> Dict[str, Any]:
    """Quick check-in function"""
    guild = GuildCheckInSystem()
    return guild.agent_check_in(agent_id)


def guild_assign_task(agent_id: str, task_id: str) -> Tuple[bool, str]:
    """Quick task assignment function"""
    guild = GuildCheckInSystem()
    return guild.assign_task(agent_id, task_id)


def guild_complete_task(agent_id: str, task_id: str) -> Tuple[bool, str]:
    """Quick task completion function"""
    guild = GuildCheckInSystem()
    return guild.complete_task(agent_id, task_id)


def guild_get_available_tasks() -> List[Dict[str, Any]]:
    """Quick function to get available tasks"""
    guild = GuildCheckInSystem()
    tasks = guild.get_available_tasks()
    return [task.to_dict() for task in tasks]


def guild_status() -> Dict[str, Any]:
    """Quick function to get Guild status"""
    guild = GuildCheckInSystem()
    return guild.get_guild_status()


if __name__ == "__main__":
    # Demo usage
    print("🏰 Guild Check-In System Demo")

    guild = GuildCheckInSystem()

    # Demo agent check-in
    agent_id = "demo-agent-001"
    check_in_result = guild.agent_check_in(agent_id)

    print(f"\n📋 Check-in result for {agent_id}:")
    print(f"Status: {check_in_result['agent_status']}")
    print(f"Available tasks: {len(check_in_result['available_tasks'])}")
    print(f"Guild message: {check_in_result['guild_message']}")

    # Show available tasks
    if check_in_result["available_tasks"]:
        print("\n🎯 Available tasks:")
        for task in check_in_result["available_tasks"][:3]:  # Show first 3
            print(
                f"  - {task['task_id']}: {task['title']} (Priority {task['priority']})"
            )

    # Show Guild status
    status = guild.get_guild_status()
    print(f"\n📊 Guild Status:")
    print(f"Progress: {status['progress_percent']:.1f}%")
    print(
        f"Tasks: {status['task_counts']['completed']}/{status['task_counts']['total']} completed"
    )
    print(
        f"Agents: {status['agent_counts']['active']} active, {status['agent_counts']['available']} available"
    )
