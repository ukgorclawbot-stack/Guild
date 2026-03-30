import sys
from typing import Optional, List, Dict, Any
from core.task_board_paths import resolve_task_artifact_path
from .router_utils import _safe_text

class TaskCLI:
    """CLI interface for task management operations"""

    def __init__(self, task_manager, hub=None):
        self.task_manager = task_manager
        self.hub = hub

    async def accept_quest(self, goal: str, priority: str = "Medium"):
        """Accept a high-level goal as a Quest"""
        quest_id = await self.task_manager.accept_quest(goal=goal, priority=priority)
        print(f"\n[OK] Accepted Quest {quest_id}: {goal}")
        print(
            "     Decomposed into sub-tasks. Check 'python hub.py task list' for details.\n"
        )
        return quest_id

    def create_task(
        self,
        title: str,
        priority: str = "Medium",
        depends: Optional[str] = None,
        description: Optional[str] = None,
    ):
        """Create a new task"""
        new_id = self.task_manager.add_task(
            priority=priority,
            title=title,
            description=description or title,
            depends_on=depends or "-",
        )
        print(f"\n[OK] Created task {new_id}: {title}")
        print(f"     Priority: {priority} | Dependencies: {depends or '-'}\n")
        return new_id

    def start_task(self, task_id: str, actor: str = "Copilot"):
        """Start (claim) a task"""
        task_info = None
        status_map = {}
        if self.task_manager.guild:
            _, tasks, status_map = self.task_manager.guild.parse_board()
            task_info = next((t for t in tasks if t["id"] == task_id), None)
            if task_info:
                status = task_info["status"]
                if status.lower() != "queued":
                    print(
                        f"\n[ERROR] Task {task_id} is not queued (status: {status})\n"
                    )
                    return False
                depends_on = task_info.get("depends_on", "-")
                if depends_on and depends_on != "-":
                    dep_ids = [d.strip() for d in depends_on.split(",") if d.strip()]
                    unmet = [
                        dep
                        for dep in dep_ids
                        if status_map.get(dep, "").lower() != "done"
                    ]
                    if unmet:
                        print(
                            f"\n[BLOCKED] Task {task_id} is blocked by: {', '.join(unmet)}\n"
                        )
                        return False

        task = self.task_manager.claim_task(task_id=task_id, actor_name=actor)
        if not task:
            if task_info:
                print(f"\n[BLOCKED] Task {task_id} cannot be claimed (sync pending)\n")
                return False
            print(f"\n[ERROR] Task {task_id} not found or cannot be claimed\n")
            return False

        print(f"\n[OK] Task {task_id} claimed by {actor}")
        print(f"     Title: {task['title']}")
        artifact_path = resolve_task_artifact_path(
            task_id,
            config=getattr(self.task_manager, "config", None),
        )
        print(f"     Artifacts: {artifact_path.as_posix()}/\n")
        return True

    def validate_dependencies(self):
        """Validate task dependency graph integrity."""
        report = self.task_manager.validate_dependency_graph()
        if report.get("ok"):
            print("\n[OK] Dependency graph is valid.\n")
            return True

        print("\n[WARN] Dependency graph issues detected.")
        print(f"Total tasks: {report.get('total_tasks', 0)}")
        print(f"Total dependencies: {report.get('total_dependencies', 0)}")

        missing = report.get("missing_dependencies", [])
        if missing:
            print("\nMissing dependencies:")
            for entry in missing:
                missing_list = ", ".join(entry.get("missing", []))
                print(f"  - {entry.get('task_id')}: {missing_list}")

        duplicates = report.get("duplicate_dependencies", [])
        if duplicates:
            print("\nDuplicate dependencies:")
            for entry in duplicates:
                dupes = ", ".join(entry.get("duplicates", []))
                print(f"  - {entry.get('task_id')}: {dupes}")

        self_deps = report.get("self_dependencies", [])
        if self_deps:
            print("\nSelf-referential dependencies:")
            for task_id in self_deps:
                print(f"  - {task_id}")

        cycles = report.get("cycles", [])
        if cycles:
            print("\nCycles:")
            for cycle in cycles:
                print(f"  - {' -> '.join(cycle)}")

        print("")
        return False

    def complete_task(self, task_id: str):
        """Mark task as complete."""
        return self.task_manager.complete_task(task_id)

    def list_tasks(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        assignee: Optional[str] = None,
    ):
        """List tasks with optional filters."""
        if not self.task_manager.guild:
            print("\n[ERROR] Guild board not available\n")
            return

        _, tasks, _ = self.task_manager.guild.parse_board()

        filtered = tasks
        if status:
            filtered = [t for t in filtered if t["status"].lower() == status.lower()]
        if priority:
            filtered = [
                t for t in filtered if t["priority"].lower() == priority.lower()
            ]
        if assignee:
            filtered = [
                t
                for t in filtered
                if t.get("assignee", "-").lower() == assignee.lower()
            ]

        if not filtered:
            print("\n[!] No tasks match the filters\n")
            return

        print(f"\nTASKS ({len(filtered)} found)")
        print("-" * 100)
        print(
            f"{'ID':<12} | {'Priority':<10} | {'Status':<14} | {'Assignee':<12} | {'Title'}"
        )
        print("-" * 100)

        for t in filtered:
            assignee_display = t.get("assignee", "-")
            safe_title = _safe_text(t.get("title", ""))
            print(
                f"{t['id']:<12} | {t['priority']:<10} | {t['status']:<14} | {assignee_display:<12} | {safe_title[:50]}"
            )

        print("-" * 100 + "\n")

    def show_task(self, task_id: str):
        """Show full task details."""
        status = self.task_manager.get_task_status(task_id)
        if "error" in status:
            print(f"\n[ERROR] {status['error']}\n")
            return

        print(f"\nTASK DETAILS: {task_id}")
        print("=" * 80)
        print(f"Title:        {_safe_text(status.get('title', ''))}")
        print(f"Priority:     {status['priority']}")
        print(f"Status:       {status['status']}")
        print(f"Assignee:     {status.get('assignee', 'Unassigned')}")
        print(f"Dependencies: {status.get('depends_on', 'None')}")
        print(f"Created:      {status.get('created', 'Unknown')}")
        print(f"Updated:      {status.get('updated', 'Unknown')}")
        print("=" * 80 + "\n")

    def available_tasks(self):
        """Show tasks that can be claimed (queued with met dependencies)."""
        task = self.task_manager.find_next_claimable_task()

        if not task:
            print("\n[!] No tasks available to claim right now\n")
            return

        print("\nNEXT AVAILABLE TASK")
        print("-" * 100)
        print(f"ID:       {task['id']}")
        print(f"Priority: {task['priority']}")
        print(f"Title:    {_safe_text(task.get('title', ''))}")
        print("-" * 100)
        print(f"\nUse: python hub.py task start {task['id']} [actor_name]\n")

    async def run_mission(self, context: str):
        """Manually trigger a Mimic's Mission."""
        if not self.hub:
            from core.managers import ManagerHub
            self.hub = ManagerHub.create()

        print(f"\n[*] Starting Mimic's Mission for: '{context}'...")
        await self.hub.mimic.start_mimic_mission(context_query=context)
        print(
            "[OK] Mission complete. Check 'python hub.py task list --status pending' for proposals.\n"
        )

    async def siphon_ui(self, source_exe: str, target_project: str):
        """Trigger UI mimicry for a specific executable."""
        if not self.hub:
            from core.managers import ManagerHub
            self.hub = ManagerHub.create()

        print(f"\n[*] Siphoning UI from '{source_exe}' for '{target_project}'...")
        result = await self.hub.mimic.siphon_ui(
            source_exe=source_exe, target_project=target_project
        )
        print(f"[OK] UI Mimicry proposed. Metadata: {result.get('metadata')}")
        print(
            "     Check 'python hub.py task list --status pending' for the proposal.\n"
        )
