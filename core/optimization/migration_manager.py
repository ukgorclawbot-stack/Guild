"""Migration and compatibility tooling for optimization config."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


@dataclass
class MigrationResult:
    ok: bool
    message: str
    backup_path: Optional[str] = None


class OptimizationMigrationManager(LifecycleStateMixin):
    """Handles configuration migrations with rollback support."""

    def __init__(
        self, backup_dir: Path | str = "artifacts/optimization/migrations"
    ) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.backup_dir = Path(backup_dir)
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, object]:
        payload = (
            StatusPayloadBuilder(service_name="OptimizationMigrationManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("backup_dir", str(self.backup_dir))
            .build()
        )
        payload["type"] = "OptimizationMigrationManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "backup_dir_configured": isinstance(self.backup_dir, Path),
            "backup_dir_string_non_empty": bool(str(self.backup_dir)),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"OptimizationMigrationManager backup_dir={self.backup_dir}",
            checks=checks,
        )

    def backup_config(self, config: Dict[str, Any]) -> str:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        path = self.backup_dir / f"config_backup_{stamp}.json"
        path.write_text(json.dumps(config, indent=2), encoding="utf-8")
        return str(path)

    def convert_config(self, config: Dict[str, Any]) -> MigrationResult:
        backup_path = self.backup_config(config)
        config.setdefault("version", "1.0.0")
        config.setdefault("migrated_at", datetime.now(timezone.utc).isoformat())
        return MigrationResult(ok=True, message="converted", backup_path=backup_path)

    def rollback(self, backup_path: str) -> Dict[str, Any]:
        path = Path(backup_path)
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    def verify_migration(self, config: Dict[str, Any]) -> bool:
        return bool(config.get("version"))

    def check_plugin_interface_compatibility(
        self, interface_version: str, supported_versions: list[str]
    ) -> bool:
        return interface_version in supported_versions

    def check_protocol_coexistence(
        self, active_protocols: list[str], legacy_protocols: list[str]
    ) -> bool:
        return all(protocol in active_protocols for protocol in legacy_protocols)
