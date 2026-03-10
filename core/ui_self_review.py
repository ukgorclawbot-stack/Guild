from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import json
import re
import shutil
import subprocess

from loguru import logger
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


DEFAULT_MISSION_CONTROL_WINDOW = "AAS Mission Control"
DEFAULT_MISSION_CONTROL_PANELS = [
    {"name": "overview", "navNameHints": ["Overview"], "delayMs": 700},
    {"name": "task_board", "navNameHints": ["Task Board"], "delayMs": 700},
    {"name": "fleet_health", "navNameHints": ["Fleet Health"], "delayMs": 700},
    {"name": "live_console", "navNameHints": ["Live Console"], "delayMs": 700},
    {"name": "batch_operations", "navNameHints": ["Batch Operations"], "delayMs": 700},
    {"name": "optimization", "navNameHints": ["Optimization"], "delayMs": 700},
    {"name": "game_automation", "navNameHints": ["Game Automation"], "delayMs": 700},
    {"name": "systems", "navNameHints": ["Systems"], "delayMs": 700},
    {"name": "github_jobs", "navNameHints": ["GitHub Jobs"], "delayMs": 700},
    {"name": "security", "navNameHints": ["Security"], "delayMs": 700},
    {"name": "settings", "navNameHints": ["Settings"], "delayMs": 700},
]


@dataclass
class SelfReviewResult:
    ok: bool
    run_id: str
    output_dir: str
    zip_path: Optional[str]
    captures: List[Dict[str, Any]]
    stdout: str
    stderr: str
    exit_code: int
    config_path: str
    started_at: str
    finished_at: str
    target: str
    warnings: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "run_id": self.run_id,
            "output_dir": self.output_dir,
            "zip_path": self.zip_path,
            "captures": self.captures,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "exit_code": self.exit_code,
            "config_path": self.config_path,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "target": self.target,
            "warnings": self.warnings,
        }


class UiSelfReviewManager(LifecycleStateMixin):
    def __init__(self, workspace_root: str | Path, config: Any) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.workspace_root = Path(workspace_root).resolve()
        self.config = config
        self.output_root = self.workspace_root / "artifacts" / "ui_audits"
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.latest_manifest_path = self.output_root / "self_review_latest.json"
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        latest_exists = self.latest_manifest_path.exists()
        health_status = HealthStatus.HEALTHY if self.output_root.exists() else HealthStatus.UNHEALTHY
        payload = (
            StatusPayloadBuilder(service_name="UiSelfReviewManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("output_root_exists", self.output_root.exists())
            .with_metric("latest_manifest_exists", latest_exists)
            .with_metric("workspace_root_exists", self.workspace_root.exists())
            .build()
        )
        payload["type"] = "UiSelfReviewManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "workspace_root_exists": self.workspace_root.exists(),
            "output_root_exists": self.output_root.exists(),
            "config_present": self.config is not None,
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"UiSelfReviewManager workspace={self.workspace_root}",
            checks=checks,
        )

    def run(
        self,
        *,
        target: str = "mission_control",
        app_path: Optional[str] = None,
        window_title: Optional[str] = None,
        panels: Optional[List[Any]] = None,
        screens: Optional[List[Any]] = None,
        dpi_scales: Optional[List[int]] = None,
        close_on_finish: bool = True,
        output_tag: Optional[str] = None,
    ) -> Dict[str, Any]:
        started_at = datetime.utcnow().isoformat() + "Z"
        warnings: List[str] = []
        target_key = (target or "mission_control").strip().lower()
        safe_tag = _sanitize_tag(output_tag) if output_tag else None
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_id = f"{target_key}_{timestamp}"
        if safe_tag:
            run_id = f"{run_id}_{safe_tag}"
        output_dir = self.output_root / f"self_review_{run_id}"
        output_dir.mkdir(parents=True, exist_ok=True)

        resolved_window_title = window_title or (
            DEFAULT_MISSION_CONTROL_WINDOW if target_key == "mission_control" else None
        )
        resolved_panels = _normalize_panels(panels, target_key)
        resolved_screens = _normalize_screens(screens, resolved_window_title)
        resolved_dpi = dpi_scales or [100]

        resolved_app_path = app_path
        if not resolved_app_path and target_key == "mission_control":
            resolved_app_path = self._resolve_mission_control_exe()
            if resolved_app_path is None:
                warnings.append("Mission Control executable not found; will attempt attach by window title.")

        if not resolved_app_path and not resolved_window_title:
            return {
                "ok": False,
                "error": "No app_path or window_title provided for self-review.",
                "target": target_key,
            }

        config_payload: Dict[str, Any] = {
            "projectExePath": resolved_app_path or "",
            "dpiScales": resolved_dpi,
            "dpiLabel": "auto",
            "outputFolder": str(output_dir),
            "zipOutput": str(output_dir / "ui_audit_pack.zip"),
            "waitForMainMs": 15000,
            "openScreens": False,
            "mainWindowTitleHint": resolved_window_title or "",
            "closeOnFinish": close_on_finish,
            "attachToRunning": True,
            "panels": resolved_panels,
            "screens": resolved_screens,
        }

        config_path = output_dir / "ui_self_review_config.json"
        with config_path.open("w", encoding="utf-8") as handle:
            json.dump(config_payload, handle, indent=2)

        cmd = self._resolve_runner_command()
        if cmd is None:
            return {
                "ok": False,
                "error": "UiAuditRunner not available (dotnet or compiled exe missing).",
                "target": target_key,
            }

        logger.info(f"UI self-review starting: {target_key} -> {output_dir}")
        proc = subprocess.run(
            cmd + [str(config_path)],
            cwd=str(self.workspace_root),
            capture_output=True,
            text=True,
            check=False,
        )
        finished_at = datetime.utcnow().isoformat() + "Z"

        stdout = _truncate(proc.stdout)
        stderr = _truncate(proc.stderr)

        zip_path = self._locate_zip(output_dir)
        captures = self._collect_captures(output_dir)

        result = SelfReviewResult(
            ok=proc.returncode == 0,
            run_id=run_id,
            output_dir=str(output_dir),
            zip_path=zip_path,
            captures=captures,
            stdout=stdout,
            stderr=stderr,
            exit_code=proc.returncode,
            config_path=str(config_path),
            started_at=started_at,
            finished_at=finished_at,
            target=target_key,
            warnings=warnings,
        )

        manifest_path = output_dir / "manifest.json"
        manifest_path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
        self.latest_manifest_path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")

        logger.info(f"UI self-review completed: {run_id} (code {proc.returncode})")
        return result.to_dict()

    def _resolve_runner_command(self) -> Optional[List[str]]:
        exe_candidates = [
            self.workspace_root / "UiAuditRunner" / "bin" / "Release" / "net9.0-windows10.0.22621.0" / "UiAuditRunner.exe",
            self.workspace_root / "UiAuditRunner" / "bin" / "Debug" / "net9.0-windows10.0.22621.0" / "UiAuditRunner.exe",
        ]
        for candidate in exe_candidates:
            if candidate.exists():
                return [str(candidate)]

        if shutil.which("dotnet"):
            return [
                "dotnet",
                "run",
                "--project",
                str(self.workspace_root / "UiAuditRunner" / "UiAuditRunner.csproj"),
                "--",
            ]

        return None

    def _resolve_mission_control_exe(self) -> Optional[str]:
        candidates = [
            self.workspace_root / "dashboard" / "src-tauri" / "target" / "release" / "aas-mission-control.exe",
            self.workspace_root / "dashboard" / "src-tauri" / "target" / "debug" / "aas-mission-control.exe",
        ]
        for candidate in candidates:
            if candidate.exists():
                return str(candidate)
        return None

    def _locate_zip(self, output_dir: Path) -> Optional[str]:
        zip_files = sorted(output_dir.glob("*.zip"))
        if zip_files:
            return str(zip_files[0])

        # Fallback: UiAuditRunner may have written zip to workspace root
        fallback = sorted(self.workspace_root.glob("*.zip"))
        if fallback:
            target = output_dir / fallback[0].name
            try:
                shutil.move(str(fallback[0]), str(target))
                return str(target)
            except Exception:
                return str(fallback[0])

        return None

    def _collect_captures(self, output_dir: Path) -> List[Dict[str, Any]]:
        captures = []
        for path in sorted(output_dir.glob("*.png")):
            try:
                stat = path.stat()
                captures.append({
                    "file": path.name,
                    "path": str(path),
                    "size_bytes": stat.st_size,
                })
            except Exception:
                captures.append({
                    "file": path.name,
                    "path": str(path),
                })
        return captures


def _normalize_panels(panels: Optional[List[Any]], target: str) -> List[Dict[str, Any]]:
    if panels is None:
        return DEFAULT_MISSION_CONTROL_PANELS if target == "mission_control" else []
    normalized: List[Dict[str, Any]] = []
    for item in panels:
        if isinstance(item, str):
            label = item.strip()
            if not label:
                continue
            normalized.append({"name": _slug(label), "navNameHints": [label], "delayMs": 600})
        elif isinstance(item, dict):
            name = item.get("name") or item.get("label") or "panel"
            hints = item.get("navNameHints") or item.get("nav_hints") or item.get("label")
            if isinstance(hints, str):
                hints = [h.strip() for h in hints.split(",") if h.strip()]
            normalized.append({
                "name": _slug(str(name)),
                "navNameHints": hints or [],
                "delayMs": int(item.get("delayMs") or item.get("delay_ms") or 600),
                "windowTitleContains": item.get("windowTitleContains") or item.get("window_title_contains"),
            })
    return normalized


def _normalize_screens(screens: Optional[List[Any]], window_title: Optional[str]) -> List[Dict[str, Any]]:
    if screens is None:
        if window_title:
            return [{"name": "main", "windowTitleContains": window_title}]
        return []
    normalized: List[Dict[str, Any]] = []
    for item in screens:
        if isinstance(item, str):
            label = item.strip()
            if not label:
                continue
            normalized.append({"name": _slug(label), "windowTitleContains": label})
        elif isinstance(item, dict):
            name = item.get("name") or item.get("label") or "screen"
            title = item.get("windowTitleContains") or item.get("window_title_contains") or item.get("title")
            if not title and window_title:
                title = window_title
            if title:
                normalized.append({"name": _slug(str(name)), "windowTitleContains": title})
    return normalized


def _sanitize_tag(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-")
    return cleaned[:40]


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_")
    return cleaned.lower() if cleaned else "panel"


def _truncate(value: str, limit: int = 8000) -> str:
    if not value:
        return ""
    if len(value) <= limit:
        return value
    return value[:limit] + "\n...truncated...\n"
