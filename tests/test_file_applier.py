"""Tests for File Applier Module (AAS-235)."""

import pytest
import tempfile
from pathlib import Path
from core.file_applier import (
    FileApplier, FileChange, ApplyResult, ApplyStrategy
)


class TestFileApplier:
    """Test FileApplier functionality."""

    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture
    def applier(self, temp_dir):
        """Create FileApplier instance."""
        return FileApplier(backup_dir=str(temp_dir / "backups"))

    def test_apply_single_file(self, applier, temp_dir):
        """Test applying a single file."""
        change = FileChange(
            path=str(temp_dir / "test.py"),
            content="print('hello')"
        )
        result = applier.apply_file(change)
        
        assert result.success
        assert result.action == "created"
        assert (temp_dir / "test.py").exists()
        assert (temp_dir / "test.py").read_text() == "print('hello')"

    def test_apply_multiple_files(self, applier, temp_dir):
        """Test applying multiple files."""
        changes = [
            FileChange(path=str(temp_dir / f"file{i}.py"), content=f"# File {i}")
            for i in range(3)
        ]
        results = applier.apply_changes(changes)
        
        assert len(results) == 3
        assert all(r.success for r in results)
        assert all((temp_dir / f"file{i}.py").exists() for i in range(3))

    def test_skip_existing_strategy(self, applier, temp_dir):
        """Test SKIP_EXISTING strategy."""
        test_file = temp_dir / "test.py"
        test_file.write_text("original")
        
        change = FileChange(
            path=str(test_file),
            content="new content",
            strategy=ApplyStrategy.SKIP_EXISTING
        )
        result = applier.apply_file(change)
        
        assert result.success
        assert result.action == "skipped"
        assert test_file.read_text() == "original"

    def test_backup_on_overwrite(self, applier, temp_dir):
        """Test backup creation on overwrite."""
        test_file = temp_dir / "test.py"
        test_file.write_text("original")
        
        change = FileChange(
            path=str(test_file),
            content="modified",
            strategy=ApplyStrategy.BACKUP_THEN_OVERWRITE
        )
        result = applier.apply_file(change)
        
        assert result.success
        assert result.backup_path is not None
        assert Path(result.backup_path).exists()
        assert test_file.read_text() == "modified"

    def test_merge_strategy(self, applier, temp_dir):
        """Test MERGE strategy."""
        test_file = temp_dir / "test.py"
        test_file.write_text("# Original\n")
        
        change = FileChange(
            path=str(test_file),
            content="# New content",
            strategy=ApplyStrategy.MERGE
        )
        result = applier.apply_file(change)
        
        assert result.success
        content = test_file.read_text()
        assert "# Original" in content
        assert "# New content" in content

    def test_overwrite_strategy(self, applier, temp_dir):
        """Test OVERWRITE strategy."""
        test_file = temp_dir / "test.py"
        test_file.write_text("original")
        
        change = FileChange(
            path=str(test_file),
            content="new",
            strategy=ApplyStrategy.OVERWRITE
        )
        result = applier.apply_file(change)
        
        assert result.success
        assert test_file.read_text() == "new"

    def test_create_directories(self, applier, temp_dir):
        """Test automatic directory creation."""
        change = FileChange(
            path=str(temp_dir / "deep" / "nested" / "dir" / "file.py"),
            content="content"
        )
        result = applier.apply_file(change)
        
        assert result.success
        assert (temp_dir / "deep" / "nested" / "dir" / "file.py").exists()

    def test_dry_run(self, applier, temp_dir):
        """Test dry run mode."""
        test_file = temp_dir / "test.py"
        
        change = FileChange(
            path=str(test_file),
            content="content"
        )
        result = applier.apply_file(change, dry_run=True)
        
        assert result.success
        assert not test_file.exists()

    def test_rollback_single_file(self, applier, temp_dir):
        """Test rollback of a single file."""
        test_file = temp_dir / "test.py"
        test_file.write_text("original")
        
        change = FileChange(
            path=str(test_file),
            content="modified",
            strategy=ApplyStrategy.BACKUP_THEN_OVERWRITE
        )
        result = applier.apply_file(change)
        
        # Rollback
        rollback_status = applier.rollback_changes([result])
        
        assert rollback_status[str(test_file)]
        assert test_file.read_text() == "original"

    def test_rollback_multiple_files(self, applier, temp_dir):
        """Test rollback of multiple files."""
        changes = [
            FileChange(
                path=str(temp_dir / f"file{i}.py"),
                content=f"file {i}"
            )
            for i in range(3)
        ]
        results = applier.apply_changes(changes)
        
        # Rollback
        rollback_status = applier.rollback_changes(results)
        
        assert all(rollback_status.values())
        assert not any((temp_dir / f"file{i}.py").exists() for i in range(3))

    def test_get_stats(self, applier, temp_dir):
        """Test statistics collection."""
        changes = [
            FileChange(path=str(temp_dir / f"file{i}.py"), content="x" * 100)
            for i in range(5)
        ]
        applier.apply_changes(changes)
        
        stats = applier.get_stats()
        
        assert stats["total_changes"] == 5
        assert stats["successful"] == 5
        assert stats["failed"] == 0
        assert stats["total_bytes_written"] == 500

    def test_file_encoding(self, applier, temp_dir):
        """Test different file encodings."""
        change = FileChange(
            path=str(temp_dir / "utf8.py"),
            content="# -*- coding: utf-8 -*-\n# 你好",
            encoding="utf-8"
        )
        result = applier.apply_file(change)
        
        assert result.success
        assert "你好" in (temp_dir / "utf8.py").read_text(encoding="utf-8")

    def test_error_handling(self, applier):
        """Test error handling."""
        change = FileChange(
            path="/invalid/path/that/should/fail/file.py",
            content="content"
        )
        result = applier.apply_file(change)
        
        assert not result.success
        assert result.error is not None
        assert result.action == "failed"

    def test_backup_id(self, applier, temp_dir):
        """Test backup with custom ID."""
        test_file = temp_dir / "test.py"
        test_file.write_text("original")
        
        change = FileChange(
            path=str(test_file),
            content="modified",
            backup_id="custom_backup",
            strategy=ApplyStrategy.BACKUP_THEN_OVERWRITE
        )
        result = applier.apply_file(change)
        
        assert result.success
        assert "custom_backup" in result.backup_path

    def test_file_hash_tracking(self, applier, temp_dir):
        """Test file hash tracking."""
        change = FileChange(
            path=str(temp_dir / "test.py"),
            content="content123"
        )
        result = applier.apply_file(change)
        
        assert result.success
        assert str(temp_dir / "test.py") in applier._file_hashes
        assert len(applier._file_hashes[str(temp_dir / "test.py")]) == 64  # SHA256

    def test_merge_duplicate_content(self, applier, temp_dir):
        """Test merging when content already exists."""
        test_file = temp_dir / "test.py"
        content = "# Same content"
        test_file.write_text(content)
        
        change = FileChange(
            path=str(test_file),
            content=content,
            strategy=ApplyStrategy.MERGE
        )
        result = applier.apply_file(change)
        
        assert result.success
        # Content should not be duplicated
        assert test_file.read_text().count(content) == 1
