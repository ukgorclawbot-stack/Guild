"""Tests for CLI task management."""

import pytest
from datetime import datetime
from core.cli_task_manager import (
    CLITaskManager, CLITask, TaskStatus, TaskFilter
)


class TestCLITask:
    """Test CLI task model."""

    def test_task_creation(self):
        """Test basic task creation."""
        task = CLITask(
            task_id="task_001",
            name="Test Task"
        )

        assert task.task_id == "task_001"
        assert task.name == "Test Task"
        assert task.status == TaskStatus.PENDING
        assert task.priority == 5

    def test_task_to_dict(self):
        """Test task serialization."""
        task = CLITask(
            task_id="task_001",
            name="Test Task",
            tags=["urgent", "work"]
        )

        data = task.to_dict()

        assert data["task_id"] == "task_001"
        assert data["name"] == "Test Task"
        assert data["status"] == "pending"
        assert "urgent" in data["tags"]

    def test_task_from_dict(self):
        """Test task deserialization."""
        data = {
            "task_id": "task_001",
            "name": "Test Task",
            "status": "running",
            "priority": 3,
            "tags": ["urgent"]
        }

        task = CLITask.from_dict(data)

        assert task.task_id == "task_001"
        assert task.name == "Test Task"
        assert task.status == TaskStatus.RUNNING
        assert task.priority == 3


class TestCLITaskManager:
    """Test task manager."""

    @pytest.fixture
    def manager(self):
        """Create task manager."""
        return CLITaskManager()

    def test_create_task(self, manager):
        """Test creating a task."""
        task = manager.create_task("task_001", "Test Task")

        assert task.task_id == "task_001"
        assert manager.get_task_count() == 1

    def test_create_duplicate_task(self, manager):
        """Test creating duplicate task fails."""
        manager.create_task("task_001", "Test Task")

        with pytest.raises(ValueError):
            manager.create_task("task_001", "Another Task")

    def test_get_task(self, manager):
        """Test getting a task."""
        manager.create_task("task_001", "Test Task")

        task = manager.get_task("task_001")

        assert task is not None
        assert task.name == "Test Task"

    def test_get_nonexistent_task(self, manager):
        """Test getting nonexistent task."""
        task = manager.get_task("nonexistent")
        assert task is None

    def test_update_task_status(self, manager):
        """Test updating task status."""
        manager.create_task("task_001", "Test Task")

        success = manager.update_task_status("task_001", TaskStatus.RUNNING)

        assert success
        task = manager.get_task("task_001")
        assert task.status == TaskStatus.RUNNING

    def test_delete_task(self, manager):
        """Test deleting a task."""
        manager.create_task("task_001", "Test Task")
        assert manager.get_task_count() == 1

        success = manager.delete_task("task_001")

        assert success
        assert manager.get_task_count() == 0

    def test_delete_nonexistent_task(self, manager):
        """Test deleting nonexistent task."""
        success = manager.delete_task("nonexistent")
        assert not success

    def test_list_all_tasks(self, manager):
        """Test listing all tasks."""
        manager.create_task("task_001", "Task 1", priority=5)
        manager.create_task("task_002", "Task 2", priority=3)
        manager.create_task("task_003", "Task 3", priority=7)

        tasks = manager.list_tasks()

        assert len(tasks) == 3
        # Should be sorted by priority (lowest number first)
        priorities = [t.priority for t in tasks]
        assert priorities == sorted(priorities)

    def test_list_tasks_by_status(self, manager):
        """Test filtering tasks by status."""
        manager.create_task("task_001", "Task 1")
        manager.create_task("task_002", "Task 2")
        manager.create_task("task_003", "Task 3")

        manager.update_task_status("task_001", TaskStatus.COMPLETED)
        manager.update_task_status("task_002", TaskStatus.RUNNING)

        filter_criteria = TaskFilter(status=TaskStatus.PENDING)
        tasks = manager.list_tasks(filter_criteria)

        assert len(tasks) == 1
        assert tasks[0].task_id == "task_003"

    def test_list_tasks_by_priority(self, manager):
        """Test filtering tasks by priority."""
        manager.create_task("task_001", "Task 1", priority=5)
        manager.create_task("task_002", "Task 2", priority=5)
        manager.create_task("task_003", "Task 3", priority=7)

        filter_criteria = TaskFilter(priority=5)
        tasks = manager.list_tasks(filter_criteria)

        assert len(tasks) == 2

    def test_list_tasks_by_tags(self, manager):
        """Test filtering tasks by tags."""
        manager.create_task("task_001", "Task 1", tags=["urgent"])
        manager.create_task("task_002", "Task 2", tags=["important"])
        manager.create_task("task_003", "Task 3", tags=["urgent", "important"])

        filter_criteria = TaskFilter(tags=["urgent"])
        tasks = manager.list_tasks(filter_criteria)

        assert len(tasks) == 2

    def test_list_tasks_by_search(self, manager):
        """Test searching tasks."""
        manager.create_task("task_001", "Deploy App", description="Deploy to production")
        manager.create_task("task_002", "Fix Bug", description="SQL injection issue")
        manager.create_task("task_003", "Update Docs")

        filter_criteria = TaskFilter(search_text="deploy")
        tasks = manager.list_tasks(filter_criteria)

        assert len(tasks) == 1
        assert tasks[0].task_id == "task_001"

    def test_task_count_by_status(self, manager):
        """Test getting task count by status."""
        manager.create_task("task_001", "Task 1")
        manager.create_task("task_002", "Task 2")
        manager.create_task("task_003", "Task 3")

        manager.update_task_status("task_001", TaskStatus.COMPLETED)
        manager.update_task_status("task_002", TaskStatus.RUNNING)

        counts = manager.get_task_count_by_status()

        assert counts[TaskStatus.PENDING] == 1
        assert counts[TaskStatus.RUNNING] == 1
        assert counts[TaskStatus.COMPLETED] == 1

    def test_export_import_tasks(self, manager):
        """Test exporting and importing tasks."""
        manager.create_task("task_001", "Task 1", tags=["urgent"])
        manager.create_task("task_002", "Task 2", priority=3)

        exported = manager.export_tasks()
        assert len(exported) == 2

        # Create new manager and import
        manager2 = CLITaskManager()
        count = manager2.import_tasks(exported)

        assert count == 2
        assert manager2.get_task_count() == 2

    def test_tag_task(self, manager):
        """Test tagging tasks."""
        manager.create_task("task_001", "Task 1")

        success = manager.tag_task("task_001", "urgent")

        assert success
        task = manager.get_task("task_001")
        assert "urgent" in task.tags

    def test_remove_tag(self, manager):
        """Test removing tags."""
        manager.create_task("task_001", "Task 1", tags=["urgent"])

        success = manager.remove_tag("task_001", "urgent")

        assert success
        task = manager.get_task("task_001")
        assert "urgent" not in task.tags

    def test_set_metadata(self, manager):
        """Test setting task metadata."""
        manager.create_task("task_001", "Task 1")

        success = manager.set_metadata("task_001", "assigned_to", "john")

        assert success
        task = manager.get_task("task_001")
        assert task.metadata["assigned_to"] == "john"
