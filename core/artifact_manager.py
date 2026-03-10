"""
Artifact Manager - Shared storage abstraction for multi-client support.

This module provides a unified interface for managing task artifacts,
build outputs, and reports across multiple local clients.
"""

from pathlib import Path
from loguru import logger
from datetime import datetime
from core.protocol_manager import ManagerProtocol
from core.manager_health_protocol import (
    LifecycleStateMixin,
    LifecycleState,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
)


class ArtifactManager(ManagerProtocol, LifecycleStateMixin):  # type: ignore[misc]
    """
    Manages the lifecycle and storage of AAS artifacts.

    Features:
    - Task-specific artifact directory management
    - Build output organization
    - Report generation and storage
    - Multi-client path resolution
    """

    def __init__(self, base_dir: str = "artifacts") -> None:
        """
        Initialize the ArtifactManager.

        Args:
            base_dir (str): The base directory for storing artifacts. Defaults to "artifacts".
        """
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.base_dir = Path(base_dir).resolve()
        self.guild_dir = self.base_dir / "guild"
        self.builds_dir = self.base_dir / "builds"
        self.reports_dir = self.guild_dir / "reports"
        self.ui_audits_dir = self.base_dir / "ui_audits"

        self._ensure_dirs()
        self._transition_state(LifecycleState.RUNNING)
        logger.info(f"ArtifactManager initialized at {self.base_dir}")

    def _ensure_dirs(self) -> None:
        """Ensure core artifact directories exist."""
        for d in [
            self.guild_dir,
            self.builds_dir,
            self.reports_dir,
            self.ui_audits_dir,
        ]:
            d.mkdir(parents=True, exist_ok=True)

    def get_task_dir(self, task_id: str) -> Path:
        """
        Get the artifact directory for a specific task.

        Args:
            task_id (str): The unique identifier for the task.

        Returns:
            Path: The path to the task's artifact directory.
        """
        task_dir = self.guild_dir / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        return task_dir

    def create_task_briefing(
        self, task_id: str, title: str, description: str, assignee: str
    ) -> None:
        """Initialize a BRIEFING.md for a new task with workspace context."""
        task_dir = self.get_task_dir(task_id)
        briefing_path = task_dir / "BRIEFING.md"

        if not briefing_path.exists():
            content = f"# Quest Briefing: {task_id}\n\n"
            content += f"## {title}\n\n"
            content += f"**Assignee**: {assignee}\n"
            content += "**Status**: Prepared\n"
            content += (
                f"**Timestamp**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            )

            content += "## Objective\n"
            content += f"{description}\n\n"

            content += "## Workspace Context\n"
            # Automatically identify relevant files based on description keywords (simple heuristic)
            content += "### Relevant Files\n"
            relevant_files = self._identify_relevant_files(description)
            for f in relevant_files:
                content += f"- `{f}`\n"

            content += "\n## Requirements\n"
            content += "- [ ] Follow AAS coding standards\n"
            content += "- [ ] Update relevant documentation\n"
            content += "- [ ] Verify changes with test suite\n\n"

            content += "## Handoff Instructions\n"
            content += "When complete, update the `README.md` in this directory with your implementation summary.\n"

            with open(briefing_path, "w", encoding="utf-8") as f:
                f.write(content)
            logger.info(f"Generated autonomous briefing for {task_id}")

    def _identify_relevant_files(self, context: str) -> list[str]:
        """Heuristic to find relevant files in the workspace."""
        # This is a stub that could be expanded with actual file system search
        # For now, we'll look for common patterns in the description
        found = []
        keywords = [
            "hub.py",
            "task_manager.py",
            "db_models.py",
            "web_server.py",
            "config.py",
        ]
        for kw in keywords:
            if kw.lower() in context.lower():
                found.append(f"core/{kw}" if kw != "hub.py" else kw)

        if not found:
            found.append("(No specific files identified, explore core/ directory)")
        return found

    def create_task_readme(self, task_id: str, title: str, assignee: str) -> None:
        """Initialize a README.md for a new task artifact."""
        task_dir = self.get_task_dir(task_id)
        readme_path = task_dir / "README.md"

        if not readme_path.exists():
            content = f"# Task {task_id}: {title}\n\n"
            content += f"**Assignee**: {assignee}\n"
            content += (
                f"**Created**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            )
            content += "## Implementation Summary\n(To be filled by agent)\n\n"
            content += "## Artifacts\n- \n"

            with open(readme_path, "w", encoding="utf-8") as f:
                f.write(content)
            logger.debug(f"Created README for task {task_id}")

    def store_report(self, name: str, content: str, sub_dir: str = "reports") -> Path:
        """Store a generated report."""
        target_dir = self.guild_dir / sub_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        report_path = target_dir / name

        # Git-friendly size check
        content_bytes = content.encode("utf-8")
        size_mb = len(content_bytes) / (1024 * 1024)
        if size_mb > 100:
            logger.warning(
                f"Report {name} exceeds 100MB ({size_mb:.2f}MB). Consider splitting or external storage."
            )

        with open(report_path, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"Report stored: {report_path}")

        # Autonomous Changelog: If this is a Quest completion report, update CHANGELOG.md
        if "Quest" in name and "completed" in content.lower():
            self._update_autonomous_changelog(name, content)

        return report_path

    def _update_autonomous_changelog(self, quest_name: str, summary: str):
        """Update the autonomous CHANGELOG.md."""
        changelog_path = self.base_dir / "CHANGELOG.md"
        date_str = datetime.now().strftime("%Y-%m-%d")
        entry = f"\n## [{date_str}] - {quest_name}\n"
        entry += f"{summary[:200]}...\n"

        try:
            if changelog_path.exists():
                content = changelog_path.read_text(encoding="utf-8")
                changelog_path.write_text(entry + content, encoding="utf-8")
            else:
                changelog_path.write_text(
                    "# AAS AUTONOMOUS CHANGELOG\n" + entry, encoding="utf-8"
                )
            logger.info("Updated autonomous CHANGELOG.md")
        except Exception as e:
            logger.warning(f"Failed to update changelog: {e}")

    def get_build_path(self, build_name: str) -> Path:
        """Get path for a build output."""
        return self.builds_dir / build_name

    def cleanup_old_artifacts(self, days: int = 30) -> None:
        """Remove artifacts older than specified days (placeholder for future)."""
        logger.info(f"Cleaning up artifacts older than {days} days...")
        # Implementation logic for scanning mtime and unlinking

    # ===== Protocol Implementation =====

    def get_status(self) -> dict[str, object]:
        """Return ArtifactManager status (health protocol + backward-compatible fields)."""
        payload = (
            StatusPayloadBuilder("ArtifactManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(
                HealthStatus.HEALTHY if self.base_dir.exists() else HealthStatus.UNHEALTHY
            )
            .with_metric("guild_dir_exists", self.guild_dir.exists())
            .with_metric("builds_dir_exists", self.builds_dir.exists())
            .with_metric("reports_dir_exists", self.reports_dir.exists())
            .with_metric("ui_audits_dir_exists", self.ui_audits_dir.exists())
            .with_config("base_dir", str(self.base_dir))
            .build()
        )

        # Preserve legacy top-level keys used by existing callsites.
        payload.update(
            {
                "type": "ArtifactManager",
                "version": "1.0",
                "base_dir": str(self.base_dir),
                "guild_dir": str(self.guild_dir),
            }
        )
        return payload

    def health_check(self) -> HealthCheckResult:
        """Return standardized health check for ArtifactManager."""
        base_exists = self.base_dir.exists()
        result = HealthCheckResult(
            status=HealthStatus.HEALTHY if base_exists else HealthStatus.UNHEALTHY,
            is_healthy=base_exists,
            message=(
                "Artifact storage directories available"
                if base_exists
                else "Artifact base directory unavailable"
            ),
        )
        result.add_check("base_dir_exists", base_exists)
        return result

    def validate(self) -> bool:
        """Validate ArtifactManager state."""
        return self.base_dir.exists()
