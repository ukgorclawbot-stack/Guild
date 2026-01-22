#!/usr/bin/env python3
"""
Guild Task Audit Tool

Performs comprehensive audit of Guild tasks to identify:
- Outdated/deprecated tasks
- Duplicate tasks
- Unclear/vague tasks
- Priority misalignments
- Dependency issues

Then generates a cleaned and re-prioritized task list.
"""

import json
import re
from typing import Dict, List, Set, Tuple, Any
from dataclasses import dataclass
from collections import defaultdict


@dataclass
class AuditIssue:
    task_id: str
    issue_type: str
    description: str
    severity: str  # HIGH, MEDIUM, LOW
    recommendation: str


class GuildTaskAuditor:
    def __init__(self, guild_state_path: str):
        self.guild_state_path = guild_state_path
        self.tasks = {}
        self.issues = []
        self.load_tasks()

    def load_tasks(self):
        """Load tasks from guild state file"""
        with open(self.guild_state_path, "r") as f:
            data = json.load(f)
            for task_data in data.get("tasks", []):
                self.tasks[task_data["task_id"]] = task_data

        print(f"📋 Loaded {len(self.tasks)} tasks for audit")

    def audit_all(self):
        """Run comprehensive audit"""
        print("🔍 Starting comprehensive Guild task audit...")

        self.audit_duplicates()
        self.audit_outdated_tasks()
        self.audit_vague_tasks()
        self.audit_priority_alignment()
        self.audit_dependencies()
        self.audit_roadmap_tasks()

        print(f"⚠️ Found {len(self.issues)} issues")
        return self.issues

    def audit_duplicates(self):
        """Find duplicate or near-duplicate tasks"""
        print("🔍 Auditing for duplicate tasks...")

        # Group by similar titles
        title_groups = defaultdict(list)
        for task_id, task in self.tasks.items():
            # Normalize title for comparison
            normalized = re.sub(r"[^a-zA-Z0-9\s]", "", task["title"].lower())
            normalized = re.sub(r"\s+", " ", normalized).strip()
            title_groups[normalized].append(task_id)

        # Find duplicates
        for normalized_title, task_ids in title_groups.items():
            if len(task_ids) > 1:
                self.issues.append(
                    AuditIssue(
                        task_id=", ".join(task_ids),
                        issue_type="DUPLICATE",
                        description=f"Multiple tasks with similar titles: {normalized_title}",
                        severity="HIGH",
                        recommendation="Consolidate into single task or clarify differences",
                    )
                )

    def audit_outdated_tasks(self):
        """Find potentially outdated tasks"""
        print("🔍 Auditing for outdated tasks...")

        outdated_patterns = [
            r"migrate.*to.*api",  # API migrations that may be done
            r"add.*gradle.*wrapper",  # Basic setup tasks
            r"add.*gitignore",  # Basic setup tasks
            r"update.*manifest",  # Basic setup tasks
            r"replace.*compose.*placeholder",  # Temporary tasks
        ]

        for task_id, task in self.tasks.items():
            title_lower = task["title"].lower()
            description_lower = task["description"].lower()

            for pattern in outdated_patterns:
                if re.search(pattern, title_lower) or re.search(
                    pattern, description_lower
                ):
                    self.issues.append(
                        AuditIssue(
                            task_id=task_id,
                            issue_type="POTENTIALLY_OUTDATED",
                            description=f"Task may be outdated: {task['title']}",
                            severity="MEDIUM",
                            recommendation="Review if still relevant or already completed",
                        )
                    )
                    break

    def audit_vague_tasks(self):
        """Find vague or unclear tasks"""
        print("🔍 Auditing for vague tasks...")

        vague_indicators = [
            "unknown",
            "tbd",
            "to be determined",
            "placeholder",
            "misc",
            "various",
            "general",
            "improve",
            "enhance",
            "optimize",
        ]

        for task_id, task in self.tasks.items():
            title_lower = task["title"].lower()
            description_lower = task["description"].lower()

            # Check for vague indicators
            for indicator in vague_indicators:
                if indicator in title_lower or indicator in description_lower:
                    self.issues.append(
                        AuditIssue(
                            task_id=task_id,
                            issue_type="VAGUE",
                            description=f"Task is vague or unclear: {task['title']}",
                            severity="MEDIUM",
                            recommendation="Clarify specific requirements and deliverables",
                        )
                    )
                    break

            # Check for very short descriptions
            if len(task["description"]) < 20:
                self.issues.append(
                    AuditIssue(
                        task_id=task_id,
                        issue_type="INSUFFICIENT_DETAIL",
                        description=f"Task has insufficient detail: {task['title']}",
                        severity="LOW",
                        recommendation="Add more detailed description",
                    )
                )

    def audit_roadmap_tasks(self):
        """Find roadmap/documentation tasks that may be outdated"""
        print("🔍 Auditing roadmap and documentation tasks...")

        roadmap_pattern = r"(roadmap|master_roadmap|next_100_tasks)\.md"

        roadmap_tasks = []
        for task_id, task in self.tasks.items():
            if re.search(roadmap_pattern, task["title"].lower()) or re.search(
                roadmap_pattern, task["description"].lower()
            ):
                roadmap_tasks.append(task_id)

        if len(roadmap_tasks) > 10:  # Too many roadmap tasks
            self.issues.append(
                AuditIssue(
                    task_id=f"Multiple ({len(roadmap_tasks)} tasks)",
                    issue_type="EXCESSIVE_ROADMAP_TASKS",
                    description=f"Found {len(roadmap_tasks)} roadmap/documentation tasks",
                    severity="HIGH",
                    recommendation="Consolidate roadmap tasks into fewer, more focused tasks",
                )
            )

    def audit_priority_alignment(self):
        """Check for priority misalignments"""
        print("🔍 Auditing priority alignment...")

        # Count tasks by priority
        priority_counts = defaultdict(int)
        for task in self.tasks.values():
            priority_counts[task["priority"]] += 1

        # Check for too many P1 tasks
        if priority_counts[1] > 50:
            self.issues.append(
                AuditIssue(
                    task_id="PRIORITY_SYSTEM",
                    issue_type="TOO_MANY_P1",
                    description=f"Too many P1 tasks ({priority_counts[1]})",
                    severity="HIGH",
                    recommendation="Re-evaluate priorities - not everything can be P1",
                )
            )

        # Check for tasks with unclear priority justification
        high_priority_patterns = [
            r"add.*video.*tutorial",
            r"add.*screenshot.*test",
            r"add.*demo.*mode",
            r"tune.*theme.*color",
        ]

        for task_id, task in self.tasks.items():
            if task["priority"] == 1:  # P1 task
                title_lower = task["title"].lower()
                for pattern in high_priority_patterns:
                    if re.search(pattern, title_lower):
                        self.issues.append(
                            AuditIssue(
                                task_id=task_id,
                                issue_type="PRIORITY_MISMATCH",
                                description=f"P1 task seems low priority: {task['title']}",
                                severity="MEDIUM",
                                recommendation="Consider lowering priority to P2 or P3",
                            )
                        )
                        break

    def audit_dependencies(self):
        """Check for dependency issues"""
        print("🔍 Auditing dependencies...")

        # Find circular dependencies
        def has_circular_dependency(task_id, visited, path):
            if task_id in path:
                return True
            if task_id in visited:
                return False

            visited.add(task_id)
            path.add(task_id)

            task = self.tasks.get(task_id)
            if task:
                for dep_id in task.get("dependencies", []):
                    if has_circular_dependency(dep_id, visited, path):
                        return True

            path.remove(task_id)
            return False

        visited = set()
        for task_id in self.tasks:
            if task_id not in visited:
                if has_circular_dependency(task_id, visited, set()):
                    self.issues.append(
                        AuditIssue(
                            task_id=task_id,
                            issue_type="CIRCULAR_DEPENDENCY",
                            description=f"Circular dependency detected involving {task_id}",
                            severity="HIGH",
                            recommendation="Break circular dependency chain",
                        )
                    )

        # Find missing dependencies
        for task_id, task in self.tasks.items():
            for dep_id in task.get("dependencies", []):
                if dep_id not in self.tasks:
                    self.issues.append(
                        AuditIssue(
                            task_id=task_id,
                            issue_type="MISSING_DEPENDENCY",
                            description=f"Task {task_id} depends on non-existent task {dep_id}",
                            severity="HIGH",
                            recommendation="Remove invalid dependency or create missing task",
                        )
                    )

    def generate_cleanup_recommendations(self):
        """Generate specific cleanup recommendations"""
        print("📝 Generating cleanup recommendations...")

        recommendations = {
            "tasks_to_remove": [],
            "tasks_to_consolidate": [],
            "tasks_to_reprioritize": [],
            "tasks_to_clarify": [],
        }

        for issue in self.issues:
            if issue.issue_type == "DUPLICATE":
                recommendations["tasks_to_consolidate"].append(issue.task_id)
            elif issue.issue_type == "POTENTIALLY_OUTDATED":
                recommendations["tasks_to_remove"].append(issue.task_id)
            elif issue.issue_type == "PRIORITY_MISMATCH":
                recommendations["tasks_to_reprioritize"].append(issue.task_id)
            elif issue.issue_type in ["VAGUE", "INSUFFICIENT_DETAIL"]:
                recommendations["tasks_to_clarify"].append(issue.task_id)

        return recommendations

    def generate_audit_report(self):
        """Generate comprehensive audit report"""
        print("📊 Generating audit report...")

        # Group issues by severity
        issues_by_severity = defaultdict(list)
        for issue in self.issues:
            issues_by_severity[issue.severity].append(issue)

        # Generate statistics
        total_tasks = len(self.tasks)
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
# 🔍 GUILD TASK AUDIT REPORT

## 📊 Current Statistics
- **Total Tasks**: {total_tasks}
- **Completed**: {completed_tasks} ({completed_tasks/total_tasks*100:.1f}%)
- **Available**: {available_tasks} ({available_tasks/total_tasks*100:.1f}%)

## 🎯 Priority Distribution
- **P1 (Critical)**: {priority_counts[1]} tasks
- **P2 (Medium)**: {priority_counts[2]} tasks
- **P3 (Low)**: {priority_counts[3]} tasks

## 📂 Top Categories
"""

        for category, count in sorted(
            category_counts.items(), key=lambda x: x[1], reverse=True
        )[:10]:
            report += f"- **{category}**: {count} tasks\n"

        report += f"""
## ⚠️ Issues Found: {len(self.issues)}

### 🔴 HIGH Severity: {len(issues_by_severity['HIGH'])}
"""
        for issue in issues_by_severity["HIGH"]:
            report += f"- **{issue.issue_type}**: {issue.description}\n"
            report += f"  - *Recommendation*: {issue.recommendation}\n\n"

        report += f"""
### 🟡 MEDIUM Severity: {len(issues_by_severity['MEDIUM'])}
"""
        for issue in issues_by_severity["MEDIUM"][:10]:  # Show top 10
            report += f"- **{issue.issue_type}**: {issue.description}\n"

        if len(issues_by_severity["MEDIUM"]) > 10:
            report += f"- ... and {len(issues_by_severity['MEDIUM']) - 10} more medium issues\n"

        report += f"""
### 🟢 LOW Severity: {len(issues_by_severity['LOW'])}

## 🧹 Cleanup Recommendations

"""

        recommendations = self.generate_cleanup_recommendations()

        if recommendations["tasks_to_remove"]:
            report += f"### Tasks to Review for Removal ({len(recommendations['tasks_to_remove'])})\n"
            for task_id in recommendations["tasks_to_remove"][:10]:
                task = self.tasks.get(task_id, {})
                report += f"- `{task_id}`: {task.get('title', 'Unknown')}\n"

        if recommendations["tasks_to_consolidate"]:
            report += f"### Tasks to Consolidate ({len(recommendations['tasks_to_consolidate'])})\n"
            for task_group in recommendations["tasks_to_consolidate"][:5]:
                report += f"- {task_group}\n"

        if recommendations["tasks_to_reprioritize"]:
            report += f"### Tasks to Re-prioritize ({len(recommendations['tasks_to_reprioritize'])})\n"
            for task_id in recommendations["tasks_to_reprioritize"][:10]:
                task = self.tasks.get(task_id, {})
                report += f"- `{task_id}`: {task.get('title', 'Unknown')} (currently P{task.get('priority', '?')})\n"

        report += """
## 🎯 Recommended Actions

1. **Immediate**: Address HIGH severity issues
2. **Short-term**: Consolidate duplicate tasks
3. **Medium-term**: Re-prioritize misaligned tasks
4. **Long-term**: Clarify vague tasks and improve descriptions

## 📈 Expected Impact

After cleanup:
- **Reduced task count**: ~20-30% reduction
- **Clearer priorities**: Better P1/P2/P3 distribution
- **Improved focus**: Eliminate outdated/duplicate work
- **Better coordination**: Clear dependencies and requirements
"""

        return report


def main():
    auditor = GuildTaskAuditor(
        ".kiro/specs/meta-learning-architecture/guild_state.json"
    )

    # Run audit
    issues = auditor.audit_all()

    # Generate report
    report = auditor.generate_audit_report()

    # Save report
    with open("GUILD_AUDIT_REPORT.md", "w", encoding="utf-8") as f:
        f.write(report)

    print(f"✅ Audit complete! Report saved to GUILD_AUDIT_REPORT.md")
    print(f"📊 Summary: {len(issues)} issues found across {len(auditor.tasks)} tasks")


if __name__ == "__main__":
    main()
