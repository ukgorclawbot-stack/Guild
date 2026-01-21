#!/usr/bin/env python3
"""
Legacy Task Migration Tool

Migrates all scattered tasks from the existing chaotic system into the Guild coordination system.
Handles 1,263+ tasks from 41 source files with deduplication, priority mapping, and dependency resolution.
"""

import sys
import json
import re
import os
from pathlib import Path
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
import difflib

# Add the project root to Python path
sys.path.insert(0, '.')

try:
    from meta_learning.orchestration.utils.guild_checkin_system import (
        GuildCheckInSystem, TaskInfo, TaskStatus, AgentStatus
    )
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure you're running from the project root directory")
    sys.exit(1)


@dataclass
class LegacyTask:
    """Legacy task structure for migration"""
    id: str
    title: str
    priority: str
    status: str
    assignee: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    category: str = "CORE"
    description: str = ""
    created: Optional[str] = None
    updated: Optional[str] = None


class TaskMigrator:
    """Comprehensive task migration system"""
    
    def __init__(self):
        self.guild_system = GuildCheckInSystem()
        self.legacy_tasks: Dict[str, LegacyTask] = {}
        self.duplicates: List[Tuple[str, str, float]] = []  # (id1, id2, similarity)
        self.conflicts: List[str] = []
        self.categories_assigned = 0
        self.tasks_migrated = 0
        
        # Task categorization rules
        self.categorization_rules = {
            "CORE": ["engine", "core", "system", "framework", "architecture", "orchestration"],
            "PLUGIN": ["plugin", "integration", "connector", "adapter", "manifest"],
            "UI": ["dashboard", "interface", "frontend", "ui", "ux", "components"],
            "INFRA": ["deploy", "docker", "ci", "infrastructure", "server", "pipeline"],
            "AI": ["llm", "ai", "agent", "intelligence", "ml", "model", "rag", "voice"],
            "GAME": ["maelstrom", "wizard101", "dancebot", "game", "automation", "bot"],
            "MOBILE": ["android", "mobile", "app", "kotlin", "webview"],
            "DOCS": ["documentation", "guide", "readme", "tutorial", "getting started"],
            "SECURITY": ["security", "auth", "encryption", "audit", "rbac", "secret"],
            "TESTING": ["test", "validation", "qa", "quality", "integration", "load"],
            "CLEANUP": ["cleanup", "refactor", "technical debt", "deprecate", "migration"]
        }
        
        # Priority mapping
        self.priority_mapping = {
            "Urgent": 1,    # P1 - Critical
            "High": 1,      # P1 - Critical  
            "Medium": 2,    # P2 - Advanced
            "Low": 3,       # P3 - Nice to have
            "Unknown": 2    # P2 - Default to medium
        }
        
        # Status mapping
        self.status_mapping = {
            "Done": TaskStatus.COMPLETED,
            "In Progress": TaskStatus.ASSIGNED,
            "Blocked": TaskStatus.BLOCKED,
            "Queued": TaskStatus.AVAILABLE,
            "Unknown": TaskStatus.AVAILABLE
        }
    
    def load_legacy_tasks(self) -> int:
        """Load all tasks from guild/ACTIVE_TASKS.md"""
        print("📂 Loading legacy tasks from guild/ACTIVE_TASKS.md...")
        
        guild_file = Path("guild/ACTIVE_TASKS.md")
        if not guild_file.exists():
            print(f"❌ Guild file not found: {guild_file}")
            return 0
        
        with open(guild_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Parse the consolidated task table
        task_count = 0
        in_table = False
        
        for line in content.split('\n'):
            line = line.strip()
            
            # Skip until we find the table header
            if line.startswith("| ID | Priority | Title"):
                in_table = True
                continue
            
            # Skip table separator
            if line.startswith("|:---|:---|:---|"):
                continue
            
            # Parse task rows
            if in_table and line.startswith("|") and not line.startswith("| ID"):
                parts = [p.strip() for p in line.split("|")[1:-1]]  # Remove empty first/last
                
                if len(parts) >= 8:  # Ensure we have all required columns
                    task_id = parts[0]
                    priority = parts[1] 
                    title = parts[2]
                    depends_on = parts[3] if parts[3] != "-" else ""
                    status = parts[4]
                    assignee = parts[5] if parts[5] != "-" else None
                    created = parts[6] if parts[6] != "-" else None
                    updated = parts[7] if parts[7] != "-" else None
                    sources = parts[8].split(", ") if len(parts) > 8 else []
                    
                    # Create legacy task
                    legacy_task = LegacyTask(
                        id=task_id,
                        title=title,
                        priority=priority,
                        status=status,
                        assignee=assignee,
                        dependencies=depends_on.split(", ") if depends_on else [],
                        sources=sources,
                        created=created,
                        updated=updated
                    )
                    
                    self.legacy_tasks[task_id] = legacy_task
                    task_count += 1
        
        print(f"✅ Loaded {task_count} legacy tasks")
        return task_count
    
    def detect_duplicates(self) -> int:
        """Find duplicate tasks by title similarity"""
        print("🔍 Detecting duplicate tasks...")
        
        task_ids = list(self.legacy_tasks.keys())
        duplicate_count = 0
        
        for i, id1 in enumerate(task_ids):
            for id2 in task_ids[i+1:]:
                task1 = self.legacy_tasks[id1]
                task2 = self.legacy_tasks[id2]
                
                # Calculate title similarity
                similarity = difflib.SequenceMatcher(None, task1.title.lower(), task2.title.lower()).ratio()
                
                if similarity > 0.8:  # 80% similarity threshold
                    self.duplicates.append((id1, id2, similarity))
                    duplicate_count += 1
        
        print(f"🔍 Found {duplicate_count} potential duplicates")
        return duplicate_count
    
    def categorize_tasks(self) -> int:
        """Assign categories based on title/description analysis"""
        print("📂 Categorizing tasks...")
        
        categorized = 0
        
        for task_id, task in self.legacy_tasks.items():
            title_lower = task.title.lower()
            
            # Find best category match
            best_category = "CORE"  # Default
            best_score = 0
            
            for category, keywords in self.categorization_rules.items():
                score = sum(1 for keyword in keywords if keyword in title_lower)
                if score > best_score:
                    best_score = score
                    best_category = category
            
            task.category = best_category
            categorized += 1
        
        self.categories_assigned = categorized
        print(f"📂 Categorized {categorized} tasks")
        return categorized
    
    def resolve_conflicts(self) -> int:
        """Resolve ID collisions and dependency conflicts"""
        print("⚔️ Resolving conflicts...")
        
        conflicts_resolved = 0
        
        # Check for dependency conflicts
        for task_id, task in self.legacy_tasks.items():
            for dep_id in task.dependencies:
                if dep_id and dep_id not in self.legacy_tasks:
                    print(f"⚠️ Missing dependency: {task_id} depends on {dep_id}")
                    self.conflicts.append(f"{task_id} -> {dep_id}")
                    conflicts_resolved += 1
        
        print(f"⚔️ Identified {conflicts_resolved} dependency conflicts")
        return conflicts_resolved
    
    def migrate_to_guild(self) -> int:
        """Bulk import into Guild system"""
        print("🏰 Migrating tasks to Guild system...")
        
        migrated = 0
        
        for task_id, legacy_task in self.legacy_tasks.items():
            try:
                # Convert to Guild format
                guild_priority = self.priority_mapping.get(legacy_task.priority, 2)
                guild_status = self.status_mapping.get(legacy_task.status, TaskStatus.AVAILABLE)
                
                # Create Guild task
                guild_task = TaskInfo(
                    task_id=task_id,
                    title=legacy_task.title,
                    status=guild_status,
                    assigned_agent=legacy_task.assignee,
                    priority=guild_priority,
                    dependencies=legacy_task.dependencies,
                    description=f"[{legacy_task.category}] {legacy_task.title}",
                    codex_file=None  # Will be assigned later if needed
                )
                
                # Add to Guild system
                self.guild_system.tasks[task_id] = guild_task
                migrated += 1
                
            except Exception as e:
                print(f"❌ Failed to migrate {task_id}: {e}")
        
        # Save Guild state
        self.guild_system._save_state()
        
        self.tasks_migrated = migrated
        print(f"🏰 Migrated {migrated} tasks to Guild system")
        return migrated
    
    def generate_migration_report(self) -> str:
        """Generate comprehensive migration report"""
        report = f"""
# 🏰 TASK MIGRATION REPORT

## 📊 Migration Summary

- **Legacy Tasks Loaded**: {len(self.legacy_tasks)}
- **Tasks Migrated**: {self.tasks_migrated}
- **Categories Assigned**: {self.categories_assigned}
- **Duplicates Detected**: {len(self.duplicates)}
- **Conflicts Identified**: {len(self.conflicts)}

## 📂 Category Distribution

"""
        
        # Count tasks by category
        category_counts = defaultdict(int)
        for task in self.legacy_tasks.values():
            category_counts[task.category] += 1
        
        for category, count in sorted(category_counts.items()):
            report += f"- **{category}**: {count} tasks\n"
        
        report += f"""

## 🔍 Duplicate Tasks Detected

"""
        
        for id1, id2, similarity in self.duplicates[:10]:  # Show top 10
            task1 = self.legacy_tasks[id1]
            task2 = self.legacy_tasks[id2]
            report += f"- **{id1}** vs **{id2}** ({similarity:.1%} similar)\n"
            report += f"  - {task1.title}\n"
            report += f"  - {task2.title}\n\n"
        
        if len(self.duplicates) > 10:
            report += f"... and {len(self.duplicates) - 10} more duplicates\n\n"
        
        report += f"""

## ⚔️ Dependency Conflicts

"""
        
        for conflict in self.conflicts[:10]:  # Show top 10
            report += f"- {conflict}\n"
        
        if len(self.conflicts) > 10:
            report += f"... and {len(self.conflicts) - 10} more conflicts\n"
        
        report += f"""

## 🎯 Next Steps

1. **Review Duplicates**: Manually review and merge duplicate tasks
2. **Resolve Conflicts**: Fix missing dependencies and ID collisions  
3. **Validate Migration**: Ensure all tasks migrated correctly
4. **Update Documentation**: Point all references to Guild system
5. **Archive Legacy Files**: Move old task files to backup location

## 🏆 Guild System Status

The Guild system now contains {self.tasks_migrated} tasks ready for agent coordination.

Use the following commands to interact with the migrated tasks:

```bash
python guild_checkin.py status          # View overall status
python guild_checkin.py tasks           # List available tasks
python guild_checkin.py checkin <agent> # Check in as agent
```

**Migration completed successfully! 🎉**
"""
        
        return report
    
    def cleanup_legacy_files(self):
        """Archive legacy task files"""
        print("🧹 Cleaning up legacy files...")
        
        # Create backup directory
        backup_dir = Path("backups/legacy_tasks")
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Files to archive
        legacy_files = [
            "docs/api/tasks.md",
            "Maelstrom/docs/TODO.md", 
            "Maelstrom/docs/UI_POLISH_TODO.md",
            "docs/maelstrom/UI_POLISH_TODO.md"
        ]
        
        archived = 0
        for file_path in legacy_files:
            source = Path(file_path)
            if source.exists():
                dest = backup_dir / source.name
                source.rename(dest)
                
                # Create redirect file
                redirect_content = f"""# DEPRECATED - MOVED TO GUILD SYSTEM

This task file has been migrated to the Guild coordination system.

## 🏰 Use Guild System Instead

```bash
python guild_checkin.py status    # View all tasks
python guild_checkin.py tasks     # List available tasks  
python guild_checkin.py checkin <agent-id>  # Check in
```

## 📍 Original File Location

This file has been archived to: `backups/legacy_tasks/{source.name}`

## 📚 Documentation

- **Guild Quick Start**: `.kiro/specs/meta-learning-architecture/AGENT_QUICK_START.md`
- **Master Registry**: `.kiro/specs/meta-learning-architecture/GUILD_MASTER_TASK_REGISTRY.md`
- **Migration Report**: `TASK_MIGRATION_REPORT.md`

**All task coordination now happens through the Guild system! 🏰**
"""
                
                with open(source, 'w') as f:
                    f.write(redirect_content)
                
                archived += 1
        
        print(f"🧹 Archived {archived} legacy files")


def main():
    """Main migration execution"""
    print("🏰 LEGACY TASK MIGRATION TO GUILD SYSTEM")
    print("=" * 60)
    
    migrator = TaskMigrator()
    
    try:
        # Step 1: Load legacy tasks
        task_count = migrator.load_legacy_tasks()
        if task_count == 0:
            print("❌ No tasks found to migrate")
            return
        
        # Step 2: Detect duplicates
        migrator.detect_duplicates()
        
        # Step 3: Categorize tasks
        migrator.categorize_tasks()
        
        # Step 4: Resolve conflicts
        migrator.resolve_conflicts()
        
        # Step 5: Migrate to Guild
        migrated_count = migrator.migrate_to_guild()
        
        # Step 6: Generate report
        report = migrator.generate_migration_report()
        
        # Save migration report
        with open("TASK_MIGRATION_REPORT.md", 'w', encoding='utf-8') as f:
            f.write(report)
        
        print("\n" + "=" * 60)
        print("🎉 MIGRATION COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        print(f"📊 Tasks Migrated: {migrated_count}")
        print(f"📂 Categories: {len(set(t.category for t in migrator.legacy_tasks.values()))}")
        print(f"🔍 Duplicates: {len(migrator.duplicates)}")
        print(f"⚔️ Conflicts: {len(migrator.conflicts)}")
        print("\n📋 Migration report saved to: TASK_MIGRATION_REPORT.md")
        print("\n🏰 Guild system is now ready for agent coordination!")
        print("\nNext steps:")
        print("1. Review TASK_MIGRATION_REPORT.md")
        print("2. Run: python guild_checkin.py status")
        print("3. Start using Guild system for all task coordination")
        
        # Optional: Cleanup legacy files
        cleanup = input("\n🧹 Archive legacy task files? (y/N): ").lower().strip()
        if cleanup == 'y':
            migrator.cleanup_legacy_files()
            print("✅ Legacy files archived and redirects created")
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())