"""File Applier Module - Applies generated code to filesystem.

Handles safe file operations with backup, rollback, and validation.
Part of AAS-235 infrastructure enhancement.
"""

import shutil
import tempfile
import hashlib
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional
from loguru import logger


class ApplyStrategy(Enum):
    """File application strategies."""

    OVERWRITE = "overwrite"
    MERGE = "merge"
    SKIP_EXISTING = "skip_existing"
    BACKUP_THEN_OVERWRITE = "backup_then_overwrite"


@dataclass
class FileChange:
    """Represents a single file change."""

    path: str
    content: str
    strategy: ApplyStrategy = ApplyStrategy.BACKUP_THEN_OVERWRITE
    encoding: str = "utf-8"
    backup_id: Optional[str] = None


@dataclass
class ApplyResult:
    """Result of file application."""

    success: bool
    path: str
    action: str  # "created", "modified", "skipped", "failed"
    backup_path: Optional[str] = None
    error: Optional[str] = None
    bytes_written: int = 0
    duration_ms: float = 0.0


class FileApplier:
    """Safely applies generated code to filesystem."""

    def __init__(
        self,
        backup_dir: Optional[str] = None,
        allowed_roots: Optional[List[Path]] = None,
    ):
        """Initialize file applier.

        Args:
            backup_dir: Directory for backups. Defaults to .aas_backups
            allowed_roots: Optional list of allowed root directories for writes.
        """
        self.backup_dir = Path(backup_dir or ".aas_backups")
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self._file_hashes: Dict[str, str] = {}
        self._applied_changes: List[ApplyResult] = []
        if allowed_roots is None:
            default_roots = {
                Path.cwd(),
                Path.home(),
                Path(tempfile.gettempdir()),
            }
            self.allowed_roots = [root.resolve() for root in default_roots if root]
        else:
            self.allowed_roots = [Path(root).resolve() for root in allowed_roots]

    def _is_allowed_path(self, path: Path) -> bool:
        if not path.is_absolute() and not path.anchor:
            return True
        try:
            resolved = path.resolve()
        except Exception:
            return False
        for root in self.allowed_roots:
            try:
                resolved.relative_to(root)
                return True
            except ValueError:
                continue
        return False

    def apply_changes(
        self, changes: List[FileChange], dry_run: bool = False
    ) -> List[ApplyResult]:
        """Apply multiple file changes.

        Args:
            changes: List of file changes to apply
            dry_run: If True, only validate without applying

        Returns:
            List of apply results
        """
        results = []
        for change in changes:
            result = self.apply_file(change, dry_run=dry_run)
            results.append(result)
            if not result.success:
                logger.warning(f"Failed to apply {change.path}: {result.error}")

        self._applied_changes.extend(results)
        return results

    def apply_file(self, change: FileChange, dry_run: bool = False) -> ApplyResult:
        """Apply a single file change.

        Args:
            change: File change to apply
            dry_run: If True, only validate

        Returns:
            Apply result
        """
        start_time = datetime.now()

        try:
            path = Path(change.path)

            if not self._is_allowed_path(path):
                raise PermissionError(f"Path is outside allowed roots: {path}")

            # Ensure parent directory exists
            path.parent.mkdir(parents=True, exist_ok=True)
            path_exists = path.exists()

            # Check strategy
            if change.strategy == ApplyStrategy.SKIP_EXISTING and path_exists:
                return ApplyResult(
                    success=True,
                    path=change.path,
                    action="skipped",
                    duration_ms=(datetime.now() - start_time).total_seconds() * 1000,
                )

            # Create backup if needed
            backup_path = None
            if path_exists and change.strategy in [
                ApplyStrategy.BACKUP_THEN_OVERWRITE,
                ApplyStrategy.MERGE,
            ]:
                backup_path = self._create_backup(path, change.backup_id)

            # Apply changes
            if dry_run:
                action = "created" if not path_exists else "modified"
                bytes_written = 0
            else:
                # Read existing content for merge
                existing_content = ""
                if path_exists:
                    with open(path, "r", encoding=change.encoding) as f:
                        existing_content = f.read()

                # Determine final content
                if change.strategy == ApplyStrategy.MERGE and existing_content:
                    final_content = self._merge_content(
                        existing_content, change.content
                    )
                else:
                    final_content = change.content

                # Write file
                with open(path, "w", encoding=change.encoding) as f:
                    bytes_written = f.write(final_content)

                action = "created" if not path_exists else "modified"

                # Update hash
                self._file_hashes[change.path] = self._hash_file(path)

            return ApplyResult(
                success=True,
                path=change.path,
                action=action,
                backup_path=backup_path,
                bytes_written=bytes_written,
                duration_ms=(datetime.now() - start_time).total_seconds() * 1000,
            )

        except Exception as e:
            logger.error(f"Error applying file {change.path}: {e}")
            return ApplyResult(
                success=False,
                path=change.path,
                action="failed",
                error=str(e),
                duration_ms=(datetime.now() - start_time).total_seconds() * 1000,
            )

    def _create_backup(self, path: Path, backup_id: Optional[str] = None) -> str:
        """Create backup of existing file.

        Args:
            path: File to backup
            backup_id: Optional backup identifier

        Returns:
            Path to backup file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_id = backup_id or timestamp

        backup_name = f"{path.stem}__{backup_id}__{path.suffix.lstrip('.')}"
        backup_path = self.backup_dir / backup_name

        shutil.copy2(path, backup_path)
        logger.info(f"Created backup: {backup_path}")

        return str(backup_path)

    def _hash_file(self, path: Path) -> str:
        """Calculate SHA256 hash of file.

        Args:
            path: File to hash

        Returns:
            Hex digest of file hash
        """
        sha256_hash = hashlib.sha256()
        with open(path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    def _merge_content(self, existing: str, new: str) -> str:
        """Merge new content with existing.

        Simple strategy: add new content if not already present.

        Args:
            existing: Existing file content
            new: New content to merge

        Returns:
            Merged content
        """
        # Check if new content already exists
        if new in existing:
            return existing

        # Append with newline separator
        if existing.endswith("\n"):
            return existing + new
        else:
            return existing + "\n" + new

    def rollback_changes(self, results: List[ApplyResult]) -> Dict[str, bool]:
        """Rollback applied changes.

        Args:
            results: Apply results to rollback

        Returns:
            Map of file path to rollback success
        """
        rollback_status = {}

        for result in results:
            try:
                if result.backup_path and Path(result.backup_path).exists():
                    shutil.copy2(result.backup_path, result.path)
                    rollback_status[result.path] = True
                    logger.info(f"Rolled back {result.path}")
                else:
                    # Just remove created files
                    path = Path(result.path)
                    if path.exists():
                        path.unlink()
                        rollback_status[result.path] = True
                        logger.info(f"Removed {result.path}")
            except Exception as e:
                logger.error(f"Rollback failed for {result.path}: {e}")
                rollback_status[result.path] = False

        return rollback_status

    def get_stats(self) -> Dict:
        """Get file applier statistics.

        Returns:
            Statistics about applied changes
        """
        successful = sum(1 for r in self._applied_changes if r.success)
        failed = sum(1 for r in self._applied_changes if not r.success)
        total_bytes = sum(r.bytes_written for r in self._applied_changes)

        return {
            "total_changes": len(self._applied_changes),
            "successful": successful,
            "failed": failed,
            "total_bytes_written": total_bytes,
            "average_time_ms": (
                sum(r.duration_ms for r in self._applied_changes)
                / len(self._applied_changes)
                if self._applied_changes
                else 0
            ),
        }
