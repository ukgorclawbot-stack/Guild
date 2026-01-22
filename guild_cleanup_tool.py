#!/usr/bin/env python3
"""
Guild Task Cleanup and Re-prioritization Tool

Based on audit findings, this tool:
1. Removes outdated/deprecated tasks
2. Consolidates duplicate tasks
3. Re-prioritizes tasks based on actual business value
4. Cleans up vague/unclear tasks
5. Generates a clean, focused task list
"""

import json
import re
from typing import Dict, List, Set, Tuple, Any
from collections import defaultdict


class GuildTaskCleaner:
    def __init__(self, guild_state_path: str):
        self.guild_state_path = guild_state_path
        self.backup_path = guild_state_path + ".backup"
        self.tasks = {}
        self.agents = {}
        self.load_state()

        # Define cleanup rules
        self.tasks_to_remove = set()
        self.tasks_to_consolidate = {}  # old_id -> new_id
        self.tasks_to_reprioritize = {}  # task_id -> new_priority
        self.cleanup_stats = {
            "removed": 0,
            "consolidated": 0,
            "reprioritized": 0,
            "clarified": 0,
        }

    def load_state(self):
        """Load current guild state"""
        with open(self.guild_state_path, "r") as f:
            data = json.load(f)

            for task_data in data.get("tasks", []):
                self.tasks[task_data["task_id"]] = task_data

            for agent_data in data.get("agents", []):
                self.agents[agent_data["agent_id"]] = agent_data

        print(f"📋 Loaded {len(self.tasks)} tasks and {len(self.agents)} agents")

    def backup_state(self):
        """Create backup of current state"""
        import shutil

        shutil.copy2(self.guild_state_path, self.backup_path)
        print(f"💾 Backup created: {self.backup_path}")

    def identify_outdated_tasks(self):
        """Identify tasks that are outdated or completed elsewhere"""
        print("🔍 Identifying outdated tasks...")

        outdated_patterns = [
            # Basic setup tasks that are likely done
            (r"add.*gradle.*wrapper", "Basic Gradle setup"),
            (r"add.*gitignore", "Basic Git setup"),
            (r"update.*manifest.*internet", "Basic Android manifest setup"),
            (r"replace.*compose.*placeholder", "Temporary placeholder replacement"),
            (r"add.*android.*gradle.*gitignore", "Basic Android setup"),
            (r"enable.*viewbinding", "Basic Android setup"),
            # API migrations that may be outdated
            (r"migrate.*to.*openai.*responses.*api", "API migration may be superseded"),
            # Validation tasks for basic setup
            (r"add.*gradle.*wrapper.*validation", "Basic CI setup"),
        ]

        for task_id, task in self.tasks.items():
            if task["status"] == "completed":
                continue

            title_lower = task["title"].lower()
            description_lower = task["description"].lower()

            for pattern, reason in outdated_patterns:
                if re.search(pattern, title_lower) or re.search(
                    pattern, description_lower
                ):
                    self.tasks_to_remove.add(task_id)
                    print(f"  📌 Marked for removal: {task_id} - {reason}")
                    break

    def identify_duplicate_tasks(self):
        """Identify and plan consolidation of duplicate tasks"""
        print("🔍 Identifying duplicate tasks...")

        # Group similar tasks
        title_groups = defaultdict(list)
        for task_id, task in self.tasks.items():
            if task["status"] == "completed":
                continue

            # Normalize title for comparison
            normalized = re.sub(r"[^a-zA-Z0-9\s]", "", task["title"].lower())
            normalized = re.sub(r"\s+", " ", normalized).strip()

            # Special handling for roadmap tasks
            if "roadmap" in normalized or "next_100_tasks" in normalized:
                normalized = "roadmap_task"

            title_groups[normalized].append(task_id)

        # Plan consolidations
        for normalized_title, task_ids in title_groups.items():
            if len(task_ids) > 1:
                # Keep the first task (usually lowest ID), mark others for consolidation
                primary_task = task_ids[0]
                for duplicate_id in task_ids[1:]:
                    self.tasks_to_consolidate[duplicate_id] = primary_task
                    print(f"  📌 Consolidate {duplicate_id} -> {primary_task}")

    def identify_priority_misalignments(self):
        """Identify tasks with incorrect priorities"""
        print("🔍 Identifying priority misalignments...")

        # Define priority rules based on business impact
        high_priority_keywords = [
            "security",
            "audit",
            "authentication",
            "authorization",
            "integration",
            "api",
            "core",
            "engine",
            "pipeline",
            "health",
            "monitoring",
            "logging",
            "error",
        ]

        medium_priority_keywords = [
            "ui",
            "interface",
            "dashboard",
            "component",
            "test",
            "testing",
            "validation",
            "configuration",
        ]

        low_priority_keywords = [
            "tutorial",
            "video",
            "documentation",
            "demo",
            "theme",
            "color",
            "accessibility",
            "screenshot",
            "template",
            "example",
            "sample",
        ]

        for task_id, task in self.tasks.items():
            if task["status"] == "completed":
                continue

            title_lower = task["title"].lower()
            description_lower = task["description"].lower()
            current_priority = task["priority"]

            # Determine suggested priority
            suggested_priority = current_priority

            # Check for high priority indicators
            if any(
                keyword in title_lower or keyword in description_lower
                for keyword in high_priority_keywords
            ):
                suggested_priority = 1
            # Check for low priority indicators
            elif any(
                keyword in title_lower or keyword in description_lower
                for keyword in low_priority_keywords
            ):
                suggested_priority = 3
            # Check for medium priority indicators
            elif any(
                keyword in title_lower or keyword in description_lower
                for keyword in medium_priority_keywords
            ):
                suggested_priority = 2

            # Special rules
            if "unknown" in title_lower:
                suggested_priority = 3  # Unknown tasks are low priority

            if current_priority != suggested_priority:
                self.tasks_to_reprioritize[task_id] = suggested_priority
                print(
                    f"  📌 Reprioritize {task_id}: P{current_priority} -> P{suggested_priority}"
                )

    def consolidate_roadmap_tasks(self):
        """Consolidate excessive roadmap tasks"""
        print("🔍 Consolidating roadmap tasks...")

        roadmap_tasks = []
        for task_id, task in self.tasks.items():
            if task["status"] == "completed":
                continue

            title_lower = task["title"].lower()
            if (
                "roadmap" in title_lower
                or "next_100_tasks" in title_lower
                or "master_roadmap" in title_lower
            ):
                roadmap_tasks.append(task_id)

        if len(roadmap_tasks) > 5:
            # Keep first 3 roadmap tasks, remove the rest
            for task_id in roadmap_tasks[3:]:
                self.tasks_to_remove.add(task_id)
                print(f"  📌 Remove excessive roadmap task: {task_id}")

    def clean_vague_tasks(self):
        """Clean up vague or unclear tasks"""
        print("🔍 Cleaning vague tasks...")

        vague_tasks = []
        for task_id, task in self.tasks.items():
            if task["status"] == "completed":
                continue

            title_lower = task["title"].lower()

            # Mark very vague tasks for removal
            if (
                title_lower == "unknown"
                or len(task["description"]) < 15
                or "tbd" in title_lower
            ):
                self.tasks_to_remove.add(task_id)
                print(f"  📌 Remove vague task: {task_id}")

    def apply_cleanup(self):
        """Apply all cleanup operations"""
        print("🧹 Applying cleanup operations...")

        # Remove tasks
        for task_id in self.tasks_to_remove:
            if task_id in self.tasks:
                del self.tasks[task_id]
                self.cleanup_stats["removed"] += 1

        # Consolidate tasks (remove duplicates)
        for old_id, new_id in self.tasks_to_consolidate.items():
            if old_id in self.tasks:
                # Merge dependencies if needed
                if new_id in self.tasks:
                    old_deps = set(self.tasks[old_id].get("dependencies", []))
                    new_deps = set(self.tasks[new_id].get("dependencies", []))
                    merged_deps = list(old_deps.union(new_deps))
                    self.tasks[new_id]["dependencies"] = merged_deps

                del self.tasks[old_id]
                self.cleanup_stats["consolidated"] += 1

        # Re-prioritize tasks
        for task_id, new_priority in self.tasks_to_reprioritize.items():
            if task_id in self.tasks:
                self.tasks[task_id]["priority"] = new_priority
                self.cleanup_stats["reprioritized"] += 1

        # Clean up dependencies that reference removed tasks
        for task in self.tasks.values():
            if "dependencies" in task:
                task["dependencies"] = [
                    dep for dep in task["dependencies"] if dep in self.tasks
                ]

    def rebalance_priorities(self):
        """Rebalance priority distribution"""
        print("⚖️ Rebalancing priority distribution...")

        # Count current priorities
        priority_counts = defaultdict(int)
        for task in self.tasks.values():
            if task["status"] != "completed":
                priority_counts[task["priority"]] += 1

        total_active = sum(priority_counts.values())

        # Target distribution: 20% P1, 60% P2, 20% P3
        target_p1 = int(total_active * 0.2)
        target_p3 = int(total_active * 0.2)

        print(
            f"  Current: P1={priority_counts[1]}, P2={priority_counts[2]}, P3={priority_counts[3]}"
        )
        print(
            f"  Target: P1={target_p1}, P2={total_active - target_p1 - target_p3}, P3={target_p3}"
        )

        # If too many P1 tasks, demote some to P2
        if priority_counts[1] > target_p1:
            p1_tasks = [
                (task_id, task)
                for task_id, task in self.tasks.items()
                if task["priority"] == 1 and task["status"] != "completed"
            ]

            # Sort by some criteria (e.g., task_id) for consistent results
            p1_tasks.sort(key=lambda x: x[0])

            # Demote excess P1 tasks
            excess = priority_counts[1] - target_p1
            for i in range(excess):
                task_id, task = p1_tasks[-(i + 1)]  # Start from the end
                task["priority"] = 2
                print(f"  📉 Demoted {task_id} from P1 to P2")

    def save_cleaned_state(self):
        """Save the cleaned state"""
        print("💾 Saving cleaned state...")

        # Prepare data structure
        cleaned_data = {
            "tasks": [task for task in self.tasks.values()],
            "agents": [agent for agent in self.agents.values()],
            "last_updated": __import__("time").time(),
            "cleanup_applied": True,
            "cleanup_stats": self.cleanup_stats,
        }

        # Save to file
        with open(self.guild_state_path, "w") as f:
            json.dump(cleaned_data, f, indent=2)

        print(f"✅ Cleaned state saved with {len(self.tasks)} tasks")

    def generate_cleanup_report(self):
        """Generate cleanup report"""
        print("📊 Generating cleanup report...")

        # Calculate final statistics
        total_remaining = len(self.tasks)
        completed_tasks = len(
            [t for t in self.tasks.values() if t["status"] == "completed"]
        )
        available_tasks = len(
            [t for t in self.tasks.values() if t["status"] == "available"]
        )

        priority_counts = defaultdict(int)
        category_counts = defaultdict(int)

        for task in self.tasks.values():
            priority_counts[task["priority"]] += 1
            # Extract category from description
            if "[" in task["description"] and "]" in task["description"]:
                category = task["description"].split("[")[1].split("]")[0]
                category_counts[category] += 1

        report = f"""
# 🧹 GUILD TASK CLEANUP REPORT

## 📊 Cleanup Summary
- **Tasks Removed**: {self.cleanup_stats['removed']}
- **Tasks Consolidated**: {self.cleanup_stats['consolidated']}
- **Tasks Re-prioritized**: {self.cleanup_stats['reprioritized']}
- **Total Remaining**: {total_remaining}

## 📈 Before vs After
- **Original Tasks**: 456
- **Final Tasks**: {total_remaining}
- **Reduction**: {456 - total_remaining} tasks ({(456 - total_remaining)/456*100:.1f}%)

## 🎯 New Priority Distribution
- **P1 (Critical)**: {priority_counts[1]} tasks ({priority_counts[1]/total_remaining*100:.1f}%)
- **P2 (Medium)**: {priority_counts[2]} tasks ({priority_counts[2]/total_remaining*100:.1f}%)
- **P3 (Low)**: {priority_counts[3]} tasks ({priority_counts[3]/total_remaining*100:.1f}%)

## 📂 Category Distribution
"""

        for category, count in sorted(
            category_counts.items(), key=lambda x: x[1], reverse=True
        )[:10]:
            report += f"- **{category}**: {count} tasks\n"

        report += f"""
## ✅ Improvements Achieved

### 🎯 Better Focus
- Removed outdated/deprecated tasks
- Consolidated duplicate efforts
- Eliminated vague/unclear tasks

### 📊 Balanced Priorities
- Reduced excessive P1 tasks
- More realistic priority distribution
- Clear business value alignment

### 🔗 Clean Dependencies
- Removed broken dependency references
- Consolidated related tasks
- Clearer task relationships

## 🚀 Next Steps

1. **Review Remaining Tasks**: Validate the cleaned task list
2. **Update Assignments**: Re-assign agents to consolidated tasks
3. **Monitor Progress**: Track completion of high-priority items
4. **Regular Maintenance**: Prevent task list bloat in future

## 📋 Key Remaining Tasks (Top P1)
"""

        # Show top P1 tasks
        p1_tasks = [
            (task_id, task)
            for task_id, task in self.tasks.items()
            if task["priority"] == 1 and task["status"] == "available"
        ]
        p1_tasks.sort(key=lambda x: x[0])

        for task_id, task in p1_tasks[:10]:
            report += f"- `{task_id}`: {task['title']}\n"

        if len(p1_tasks) > 10:
            report += f"- ... and {len(p1_tasks) - 10} more P1 tasks\n"

        return report

    def run_full_cleanup(self):
        """Run the complete cleanup process"""
        print("🚀 Starting Guild task cleanup process...")

        # Create backup
        self.backup_state()

        # Identify issues
        self.identify_outdated_tasks()
        self.identify_duplicate_tasks()
        self.identify_priority_misalignments()
        self.consolidate_roadmap_tasks()
        self.clean_vague_tasks()

        # Apply changes
        self.apply_cleanup()
        self.rebalance_priorities()

        # Save results
        self.save_cleaned_state()

        # Generate report
        report = self.generate_cleanup_report()

        with open("GUILD_CLEANUP_REPORT.md", "w", encoding="utf-8") as f:
            f.write(report)

        print("✅ Cleanup complete!")
        print(f"📊 Summary:")
        print(f"  - Removed: {self.cleanup_stats['removed']} tasks")
        print(f"  - Consolidated: {self.cleanup_stats['consolidated']} tasks")
        print(f"  - Re-prioritized: {self.cleanup_stats['reprioritized']} tasks")
        print(f"  - Final count: {len(self.tasks)} tasks")
        print(f"📄 Detailed report: GUILD_CLEANUP_REPORT.md")


def main():
    cleaner = GuildTaskCleaner(
        ".kiro/specs/meta-learning-architecture/guild_state.json"
    )
    cleaner.run_full_cleanup()


if __name__ == "__main__":
    main()
