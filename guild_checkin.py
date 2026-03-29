#!/usr/bin/env python3
"""
Guild Check-In CLI Tool

Simple command-line interface for agents to check in with the Guild,
view available tasks, and manage their assignments.

Usage:
    python guild_checkin.py checkin <agent-id>
    python guild_checkin.py assign <agent-id> <task-id>
    python guild_checkin.py complete <agent-id> <task-id>
    python guild_checkin.py status
    python guild_checkin.py tasks
"""

import sys
import json
import io
from typing import List

# Force UTF-8 output to prevent Windows cp1252 encoding crashes with emojis
if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# Add the project root to Python path
sys.path.insert(0, ".")

try:
    from meta_learning.orchestration.utils.guild_checkin_system import (
        GuildCheckInSystem,
        guild_check_in,
        guild_assign_task,
        guild_complete_task,
        guild_get_available_tasks,
        guild_status,
    )
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure you're running from the project root directory")
    sys.exit(1)


def print_banner():
    """Print Guild banner"""
    print("\n" + "=" * 60)
    print("🏰 GUILD COORDINATION SYSTEM")
    print("=" * 60)


def print_help():
    """Print help information"""
    print("""
🏰 Guild Check-In CLI Tool

Commands:
  checkin <agent-id>           - Check in to the Guild
  assign <agent-id> <task-id>  - Assign a task to agent
  complete <agent-id> <task-id> - Mark task as completed
  status                       - Show Guild status
  tasks                        - List available tasks
  help                         - Show this help

Examples:
  python guild_checkin.py checkin agent-001
  python guild_checkin.py assign agent-001 12.2
  python guild_checkin.py complete agent-001 12.2
  python guild_checkin.py status
  python guild_checkin.py tasks
""")


def format_task_info(task: dict) -> str:
    """Format task information for display"""
    status_emoji = {
        "available": "🟢",
        "assigned": "🟡",
        "completed": "✅",
        "blocked": "🔴",
        "paused": "⏸️",
    }

    emoji = status_emoji.get(task["status"], "❓")
    deps = f" (deps: {', '.join(task['dependencies'])})" if task["dependencies"] else ""
    codex = f" [CodeX: {task['codex_file']}]" if task["codex_file"] else ""

    return (
        f"{emoji} {task['task_id']}: {task['title']} (P{task['priority']}){deps}{codex}"
    )


def cmd_checkin(args: List[str]):
    """Handle checkin command"""
    if len(args) < 1:
        print("❌ Error: Agent ID required")
        print("Usage: python guild_checkin.py checkin <agent-id>")
        return

    agent_id = args[0]
    print(f"🏰 Checking in agent: {agent_id}")

    try:
        result = guild_check_in(agent_id)

        print(f"\n✅ Check-in successful!")
        print(f"📊 Agent Status: {result['agent_status']}")
        print(f"📋 Current Task: {result['current_task'] or 'None'}")
        print(f"🎯 Available Tasks: {len(result['available_tasks'])}")
        print(
            f"📈 Guild Progress: {result['completed_tasks']}/{result['total_tasks']} tasks completed"
        )
        print(f"👥 Active Agents: {result['active_agents']}")

        print(f"\n💬 Guild Message:")
        print(f"   {result['guild_message']}")

        if result["available_tasks"]:
            print(f"\n🎯 Next Available Tasks:")
            for task in result["available_tasks"][:5]:  # Show top 5
                print(f"   {format_task_info(task)}")

            if len(result["available_tasks"]) > 5:
                print(f"   ... and {len(result['available_tasks']) - 5} more")

    except Exception as e:
        print(f"❌ Check-in failed: {e}")


def cmd_assign(args: List[str]):
    """Handle assign command"""
    if len(args) < 2:
        print("❌ Error: Agent ID and Task ID required")
        print("Usage: python guild_checkin.py assign <agent-id> <task-id>")
        return

    agent_id, task_id = args[0], args[1]
    print(f"📋 Assigning task {task_id} to {agent_id}")

    try:
        success, message = guild_assign_task(agent_id, task_id)

        if success:
            print(f"✅ {message}")
            print(f"🚀 Agent {agent_id} can now start working on {task_id}")
        else:
            print(f"❌ Assignment failed: {message}")

    except Exception as e:
        print(f"❌ Assignment error: {e}")


def cmd_complete(args: List[str]):
    """Handle complete command"""
    if len(args) < 2:
        print("❌ Error: Agent ID and Task ID required")
        print("Usage: python guild_checkin.py complete <agent-id> <task-id>")
        return

    agent_id, task_id = args[0], args[1]
    print(f"🎯 Completing task {task_id} for {agent_id}")

    try:
        success, message = guild_complete_task(agent_id, task_id)

        if success:
            print(f"🎉 {message}")
            print(f"✅ Task {task_id} marked as completed!")
            print(f"🔄 Agent {agent_id} is now available for new tasks")
        else:
            print(f"❌ Completion failed: {message}")

    except Exception as e:
        print(f"❌ Completion error: {e}")


def cmd_status(args: List[str]):
    """Handle status command"""
    print("📊 Getting Guild status...")

    try:
        status = guild_status()

        print(f"\n🏰 GUILD STATUS REPORT")
        print(f"{'=' * 40}")

        # Progress
        progress = status["progress_percent"]
        progress_bar = "█" * int(progress / 5) + "░" * (20 - int(progress / 5))
        print(f"📈 Overall Progress: {progress:.1f}% [{progress_bar}]")

        # Task breakdown
        tasks = status["task_counts"]
        print(f"\n📋 Task Status:")
        print(f"   ✅ Completed: {tasks['completed']}")
        print(f"   🟡 Assigned:  {tasks['assigned']}")
        print(f"   🟢 Available: {tasks['available']}")
        print(f"   🔴 Blocked:   {tasks['blocked']}")
        print(f"   📊 Total:     {tasks['total']}")

        # Agent status
        agents = status["agent_counts"]
        print(f"\n👥 Agent Status:")
        print(f"   🔥 Active:    {agents['active']}")
        print(f"   💤 Available: {agents['available']}")
        print(f"   📊 Total:     {agents['total']}")

        # Active assignments
        if status["active_assignments"]:
            print(f"\n🔥 Active Assignments:")
            for assignment in status["active_assignments"]:
                print(
                    f"   {assignment['agent_id']} → {assignment['task_id']}: {assignment['task_title']}"
                )

        # Next available tasks
        if status["available_tasks"]:
            print(f"\n🎯 Next Available Tasks:")
            for task in status["available_tasks"][:5]:
                print(f"   {format_task_info(task)}")

    except Exception as e:
        print(f"❌ Status error: {e}")


def cmd_tasks(args: List[str]):
    """Handle tasks command"""
    print("📋 Getting available tasks...")

    try:
        tasks = guild_get_available_tasks()

        if not tasks:
            print("\n🚫 No tasks currently available")
            print(
                "   All tasks are either assigned, completed, or blocked by dependencies."
            )
            return

        print(f"\n🎯 AVAILABLE TASKS ({len(tasks)} total)")
        print(f"{'=' * 50}")

        # Group by priority
        by_priority = {}
        for task in tasks:
            priority = task["priority"]
            if priority not in by_priority:
                by_priority[priority] = []
            by_priority[priority].append(task)

        for priority in sorted(by_priority.keys()):
            priority_name = {1: "HIGH", 2: "MEDIUM", 3: "LOW"}.get(
                priority, f"P{priority}"
            )
            print(f"\n🚀 PRIORITY {priority} ({priority_name}):")

            for task in by_priority[priority]:
                print(f"   {format_task_info(task)}")
                if task["description"]:
                    print(f"      📝 {task['description']}")

        print(
            f"\n💡 To assign a task: python guild_checkin.py assign <agent-id> <task-id>"
        )

    except Exception as e:
        print(f"❌ Tasks error: {e}")


def main():
    """Main CLI function"""
    if len(sys.argv) < 2:
        print_banner()
        print_help()
        return

    command = sys.argv[1].lower()
    args = sys.argv[2:]

    print_banner()

    if command == "checkin":
        cmd_checkin(args)
    elif command == "assign":
        cmd_assign(args)
    elif command == "complete":
        cmd_complete(args)
    elif command == "status":
        cmd_status(args)
    elif command == "tasks":
        cmd_tasks(args)
    elif command == "help":
        print_help()
    else:
        print(f"❌ Unknown command: {command}")
        print_help()


if __name__ == "__main__":
    main()
