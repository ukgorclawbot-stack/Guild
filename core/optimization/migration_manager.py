"""Migration and compatibility tooling for optimization config."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass
class MigrationResult:
    ok: bool
    message: str
    backup_path: Optional[str] = None


class OptimizationMigrationManager:
    """Handles configuration migrations with rollback support."""

    def __init__(
        self, backup_dir: Path | str = "artifacts/optimization/migrations"
    ) -> None:
        self.backup_dir = Path(backup_dir)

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
