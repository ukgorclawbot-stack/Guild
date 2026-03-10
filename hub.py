import asyncio
import sys
import uvicorn
import os
import threading
import webbrowser
import contextlib
import signal
import atexit
import subprocess
import shutil
from loguru import logger
from typing import Optional, Any
from pathlib import Path
import hashlib
import json
import time
from datetime import datetime, timezone
from core.config import load_config
from core.ipc_server import serve_ipc
from core.web_server import create_app
from core.preflight import run_preflight
from core.grpc_service import serve_grpc
from core.nats_bootstrap import ensure_nats_running
from core.smart_functions import WebRuntime, run_api_self_repair
from core.runtime_service_toggles import RuntimeServiceToggles
from core.runtime_service_estimator import RuntimeServiceEstimator

try:
    from PIL import Image, ImageDraw
    import pystray
except Exception:
    Image = None
    ImageDraw = None
    pystray = None


def _safe_text(value: Optional[str]) -> str:
    if value is None:
        return ""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        value.encode(encoding)
        return value
    except Exception:
        return value.encode(encoding, errors="replace").decode(
            encoding, errors="replace"
        )


def _resolve_mission_control_exe() -> Optional[Path]:
    override = os.getenv("AAS_MISSION_CONTROL_EXE")
    if override:
        path = Path(override).expanduser()
        if path.exists():
            return path

    root = Path(__file__).resolve().parent
    candidates = [
        root
        / "dashboard"
        / "src-tauri"
        / "target"
        / "release"
        / "aas-mission-control.exe",
        root
        / "dashboard"
        / "src-tauri"
        / "target"
        / "debug"
        / "aas-mission-control.exe",
    ]
    for env_key in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
        base = os.getenv(env_key)
        if not base:
            continue
        base_path = Path(base)
        candidates.append(base_path / "AAS Mission Control" / "AAS Mission Control.exe")
        candidates.append(base_path / "AAS Mission Control" / "aas-mission-control.exe")
    for path in candidates:
        if path.exists():
            return path
    return None


def _launch_mission_control() -> bool:
    path = _resolve_mission_control_exe()
    if not path:
        return False
    try:
        creation_flags = 0
        if os.name == "nt":
            creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
                subprocess, "CREATE_NEW_PROCESS_GROUP", 0
            )
        subprocess.Popen(
            [str(path)],
            cwd=str(path.parent),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
        return True
    except Exception as exc:
        logger.warning(f"Failed to launch Mission Control: {exc}")
        return False


class InlineAutomationTrayModel:
    """Caches CP5/CP6 + scheduler posture for inline tray menus."""

    REFRESH_SECONDS = 12
    PRESET_TASKS = (
        "AAS_CP56_SteadyMatrix_15m",
        "AAS_CP56_ObserveLoop_5m",
        "AAS_CP56_DispatchOnly_20m",
    )

    def __init__(self, repo_root: Path):
        self.repo_root = repo_root
        self._lock = threading.Lock()
        self._last_refresh = 0.0
        self._state: dict[str, Any] = {
            "can_control": False,
            "has_scheduler": False,
            "powershell": None,
            "cp5": "?/ ?/ ?",
            "cp6": "?/ ?/ ?",
            "strict": "unknown",
            "last_nonzero": "none",
            "tasks": {},
        }

    def get_state(self, force: bool = False) -> dict[str, Any]:
        self._refresh(force=force)
        with self._lock:
            return {
                "can_control": self._state.get("can_control", False),
                "has_scheduler": self._state.get("has_scheduler", False),
                "powershell": self._state.get("powershell"),
                "cp5": self._state.get("cp5", "?/ ?/ ?"),
                "cp6": self._state.get("cp6", "?/ ?/ ?"),
                "strict": self._state.get("strict", "unknown"),
                "last_nonzero": self._state.get("last_nonzero", "none"),
                "tasks": dict(self._state.get("tasks", {})),
            }

    def _refresh(self, force: bool = False) -> None:
        now = time.time()
        with self._lock:
            if not force and now - self._last_refresh < self.REFRESH_SECONDS:
                return

        ps_host = self._resolve_powershell_host()
        scripts = {
            "scheduled_run": self.repo_root
            / "scripts"
            / "governance"
            / "cp56_flex_scheduled_run.ps1",
            "install_scheduler": self.repo_root
            / "scripts"
            / "governance"
            / "install_cp56_flex_scheduler.ps1",
            "install_presets": self.repo_root
            / "scripts"
            / "governance"
            / "install_cp56_flex_presets.ps1",
        }
        has_scripts = all(path.exists() for path in scripts.values())

        cp5 = self._read_recommendation_triplet(
            self.repo_root
            / "artifacts"
            / "diagnostics"
            / "composition_maelstrom_cp5_collector_status.json",
            ("cp5_execute", "cp5_close", "cp5_removal_window"),
        )
        cp6 = self._read_recommendation_triplet(
            self.repo_root
            / "artifacts"
            / "diagnostics"
            / "composition_maelstrom_cp6_collector_status.json",
            ("cp6_execute", "cp6_close", "cp6_removal_window"),
        )
        strict = self._read_strict_status(
            self.repo_root
            / "artifacts"
            / "diagnostics"
            / "governance_guardrails_status.json"
        )
        last_nonzero = self._read_latest_nonzero_status(
            self.repo_root
            / "artifacts"
            / "automation"
            / "cp56_flex_scheduler_latest_nonzero.json"
        )

        task_states = self._read_scheduler_states()
        can_control = bool(ps_host and has_scripts and os.name == "nt")

        with self._lock:
            self._state = {
                "can_control": can_control,
                "has_scheduler": os.name == "nt"
                and shutil.which("schtasks") is not None,
                "powershell": ps_host,
                "cp5": cp5,
                "cp6": cp6,
                "strict": strict,
                "last_nonzero": last_nonzero,
                "tasks": task_states,
            }
            self._last_refresh = now

    def _resolve_powershell_host(self) -> Optional[str]:
        for candidate in ("pwsh", "powershell"):
            found = shutil.which(candidate)
            if found:
                return found
        if os.name == "nt":
            fallback = (
                Path(os.getenv("WINDIR", r"C:\Windows"))
                / "System32"
                / "WindowsPowerShell"
                / "v1.0"
                / "powershell.exe"
            )
            if fallback.exists():
                return str(fallback)
        return None

    def _read_recommendation_triplet(
        self, json_path: Path, keys: tuple[str, str, str]
    ) -> str:
        payload = self._read_json(json_path)
        if not payload:
            return "?/ ?/ ?"
        rec = payload.get("recommendations") or {}
        values = [str(rec.get(k, "?")).upper() for k in keys]
        return "/".join(values)

    def _read_strict_status(self, json_path: Path) -> str:
        payload = self._read_json(json_path)
        if not payload:
            return "unknown"
        checks = payload.get("checks") or {}
        settings = payload.get("settings") or {}
        strict_enabled = bool(settings.get("enforce_single_writer"))
        strict_ok = bool(checks.get("single_writer_capability"))
        if strict_enabled and strict_ok:
            return "ready"
        if strict_ok:
            return "advisory"
        return "degraded"

    def _read_latest_nonzero_status(self, json_path: Path) -> str:
        payload = self._read_json(json_path)
        if not payload:
            return "none"

        mode = str(payload.get("mode") or "?")
        exit_code = payload.get("exitCode")
        if isinstance(exit_code, int):
            exit_label = f"e{exit_code}"
        elif isinstance(exit_code, str) and exit_code.strip().lstrip("-").isdigit():
            exit_label = f"e{int(exit_code)}"
        else:
            exit_label = "e?"

        age = self._compact_age(str(payload.get("generatedUtc") or ""))
        if age:
            return f"{exit_label} {mode} {age}"
        return f"{exit_label} {mode}"

    @staticmethod
    def _compact_age(utc_stamp: str) -> str:
        if not utc_stamp:
            return ""
        try:
            stamp = datetime.fromisoformat(utc_stamp.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            delta_seconds = int(
                max(0.0, (datetime.now(timezone.utc) - stamp).total_seconds())
            )
        except Exception:
            return ""

        if delta_seconds < 60:
            return f"{delta_seconds}s"
        minutes = delta_seconds // 60
        if minutes < 60:
            return f"{minutes}m"
        hours = minutes // 60
        if hours < 48:
            return f"{hours}h"
        return f"{hours // 24}d"

    def _read_scheduler_states(self) -> dict[str, str]:
        states: dict[str, str] = {}
        if os.name != "nt" or shutil.which("schtasks") is None:
            return states
        for task_name in self.PRESET_TASKS:
            states[task_name] = self._query_task_state(task_name)
        return states

    def _query_task_state(self, task_name: str) -> str:
        try:
            proc = subprocess.run(
                ["schtasks", "/Query", "/TN", task_name, "/FO", "LIST", "/V"],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
        except Exception:
            return "unknown"

        if proc.returncode != 0:
            return "missing"

        status_value = ""
        for line in proc.stdout.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            if key.strip().lower() == "status":
                status_value = value.strip()
                break

        if not status_value:
            return "present"
        return status_value

    @staticmethod
    def _read_json(path: Path) -> Optional[dict[str, Any]]:
        try:
            if not path.exists():
                return None
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            return None


class TaskCLI:
    """CLI interface for task management operations"""

    def __init__(self, task_manager, hub=None):
        self.task_manager = task_manager
        self.hub = hub

    async def accept_quest(self, goal: str, priority: str = "Medium"):
        """Accept a high-level goal as a Quest"""
        quest_id = await self.task_manager.accept_quest(goal=goal, priority=priority)
        print(f"\n[OK] Accepted Quest {quest_id}: {goal}")
        print(
            "     Decomposed into sub-tasks. Check 'python hub.py task list' for details.\n"
        )
        return quest_id

    def create_task(
        self,
        title: str,
        priority: str = "Medium",
        depends: Optional[str] = None,
        description: Optional[str] = None,
    ):
        """Create a new task"""
        new_id = self.task_manager.add_task(
            priority=priority,
            title=title,
            description=description or title,
            depends_on=depends or "-",
        )
        print(f"\n[OK] Created task {new_id}: {title}")
        print(f"     Priority: {priority} | Dependencies: {depends or '-'}\n")
        return new_id

    def start_task(self, task_id: str, actor: str = "Copilot"):
        """Start (claim) a task"""
        task_info = None
        status_map = {}
        if self.task_manager.guild:
            _, tasks, status_map = self.task_manager.guild.parse_board()
            task_info = next((t for t in tasks if t["id"] == task_id), None)
            if task_info:
                status = task_info["status"]
                if status.lower() != "queued":
                    print(
                        f"\n[ERROR] Task {task_id} is not queued (status: {status})\n"
                    )
                    return False
                depends_on = task_info.get("depends_on", "-")
                if depends_on and depends_on != "-":
                    dep_ids = [d.strip() for d in depends_on.split(",") if d.strip()]
                    unmet = [
                        dep
                        for dep in dep_ids
                        if status_map.get(dep, "").lower() != "done"
                    ]
                    if unmet:
                        print(
                            f"\n[BLOCKED] Task {task_id} is blocked by: {', '.join(unmet)}\n"
                        )
                        return False

        task = self.task_manager.claim_task(task_id=task_id, actor_name=actor)
        if not task:
            if task_info:
                print(f"\n[BLOCKED] Task {task_id} cannot be claimed (sync pending)\n")
                return False
            print(f"\n[ERROR] Task {task_id} not found or cannot be claimed\n")
            return False

        print(f"\n[OK] Task {task_id} claimed by {actor}")
        print(f"     Title: {task['title']}")
        print(f"     Artifacts: artifacts/guild/{task_id}/\n")
        return True

    def validate_dependencies(self):
        """Validate task dependency graph integrity."""
        report = self.task_manager.validate_dependency_graph()
        if report.get("ok"):
            print("\n[OK] Dependency graph is valid.\n")
            return True

        print("\n[WARN] Dependency graph issues detected.")
        print(f"Total tasks: {report.get('total_tasks', 0)}")
        print(f"Total dependencies: {report.get('total_dependencies', 0)}")

        missing = report.get("missing_dependencies", [])
        if missing:
            print("\nMissing dependencies:")
            for entry in missing:
                missing_list = ", ".join(entry.get("missing", []))
                print(f"  - {entry.get('task_id')}: {missing_list}")

        duplicates = report.get("duplicate_dependencies", [])
        if duplicates:
            print("\nDuplicate dependencies:")
            for entry in duplicates:
                dupes = ", ".join(entry.get("duplicates", []))
                print(f"  - {entry.get('task_id')}: {dupes}")

        self_deps = report.get("self_dependencies", [])
        if self_deps:
            print("\nSelf-referential dependencies:")
            for task_id in self_deps:
                print(f"  - {task_id}")

        cycles = report.get("cycles", [])
        if cycles:
            print("\nCycles:")
            for cycle in cycles:
                print(f"  - {' -> '.join(cycle)}")

        print("")
        return False

    def complete_task(self, task_id: str):
        """Mark task as complete."""
        return self.task_manager.complete_task(task_id)

    def list_tasks(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        assignee: Optional[str] = None,
    ):
        """List tasks with optional filters."""
        if not self.task_manager.guild:
            print("\n[ERROR] Guild board not available\n")
            return

        _, tasks, _ = self.task_manager.guild.parse_board()

        filtered = tasks
        if status:
            filtered = [t for t in filtered if t["status"].lower() == status.lower()]
        if priority:
            filtered = [
                t for t in filtered if t["priority"].lower() == priority.lower()
            ]
        if assignee:
            filtered = [
                t
                for t in filtered
                if t.get("assignee", "-").lower() == assignee.lower()
            ]

        if not filtered:
            print("\n[!] No tasks match the filters\n")
            return

        print(f"\nTASKS ({len(filtered)} found)")
        print("-" * 100)
        print(
            f"{'ID':<12} | {'Priority':<10} | {'Status':<14} | {'Assignee':<12} | {'Title'}"
        )
        print("-" * 100)

        for t in filtered:
            assignee_display = t.get("assignee", "-")
            safe_title = _safe_text(t.get("title", ""))
            print(
                f"{t['id']:<12} | {t['priority']:<10} | {t['status']:<14} | {assignee_display:<12} | {safe_title[:50]}"
            )

        print("-" * 100 + "\n")

    def show_task(self, task_id: str):
        """Show full task details."""
        status = self.task_manager.get_task_status(task_id)
        if "error" in status:
            print(f"\n[ERROR] {status['error']}\n")
            return

        print(f"\nTASK DETAILS: {task_id}")
        print("=" * 80)
        print(f"Title:        {_safe_text(status.get('title', ''))}")
        print(f"Priority:     {status['priority']}")
        print(f"Status:       {status['status']}")
        print(f"Assignee:     {status.get('assignee', 'Unassigned')}")
        print(f"Dependencies: {status.get('depends_on', 'None')}")
        print(f"Created:      {status.get('created', 'Unknown')}")
        print(f"Updated:      {status.get('updated', 'Unknown')}")
        print("=" * 80 + "\n")

    def available_tasks(self):
        """Show tasks that can be claimed (queued with met dependencies)."""
        task = self.task_manager.find_next_claimable_task()

        if not task:
            print("\n[!] No tasks available to claim right now\n")
            return

        print("\nNEXT AVAILABLE TASK")
        print("-" * 100)
        print(f"ID:       {task['id']}")
        print(f"Priority: {task['priority']}")
        print(f"Title:    {_safe_text(task.get('title', ''))}")
        print("-" * 100)
        print(f"\nUse: python hub.py task start {task['id']} [actor_name]\n")

    async def run_mission(self, context: str):
        """Manually trigger a Mimic's Mission."""
        if not self.hub:
            from core.managers import ManagerHub

            self.hub = ManagerHub.create()

        print(f"\n[*] Starting Mimic's Mission for: '{context}'...")
        await self.hub.mimic.start_mimic_mission(context_query=context)
        print(
            "[OK] Mission complete. Check 'python hub.py task list --status pending' for proposals.\n"
        )

    async def siphon_ui(self, source_exe: str, target_project: str):
        """Trigger UI mimicry for a specific executable."""
        if not self.hub:
            from core.managers import ManagerHub

            self.hub = ManagerHub.create()

        print(f"\n[*] Siphoning UI from '{source_exe}' for '{target_project}'...")
        result = await self.hub.mimic.siphon_ui(
            source_exe=source_exe, target_project=target_project
        )
        print(f"[OK] UI Mimicry proposed. Metadata: {result.get('metadata')}")
        print(
            "     Check 'python hub.py task list --status pending' for the proposal.\n"
        )


class PluginCLI:
    def __init__(self, hub):
        self.hub = hub

    @staticmethod
    def _parse_json(raw: Optional[str], label: str) -> Optional[dict]:
        if raw is None:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            print(f"\n[ERROR] Invalid {label} JSON: {exc}\n")
            return None

    def list_installed(self):
        specs = self.hub.plugin_runtime.list_installed()
        running = self.hub.plugin_runtime.list_running()
        if not specs:
            print("\nNo runtime plugins installed.\n")
            return
        print("\nInstalled runtime plugins:")
        for plugin_id in sorted(specs.keys()):
            spec = specs[plugin_id]
            state = "running" if plugin_id in running else "stopped"
            print(f"  - {plugin_id} v{spec.version} ({state})")
            print(f"    venv: {spec.venv_path}")
            if spec.entry_point:
                print(f"    entry: {spec.entry_point}")
        print("")

    def list_catalog(self):
        entries = self.hub.plugin_runtime.list_catalog()
        if not entries:
            print("\nNo catalog entries found.\n")
            return
        print("\nCatalog plugins:")
        for entry in entries:
            auto_update = "auto" if entry.auto_update else "manual"
            print(f"  - {entry.plugin_id} ({auto_update})")
            print(f"    url: {entry.url}")
            print(f"    ref: {entry.ref}")
            if entry.description:
                print(f"    desc: {entry.description}")
        print("")

    def install_git(self, plugin_id: str, url: str, ref: str):
        record = self.hub.plugin_installer.install_git(plugin_id, url, ref)
        print(f"\n[OK] Installed {record.id} v{record.version}")
        print(f"     Runtime: {record.runtime_path}\n")

    def install_from_catalog(self, plugin_id: str, ref: Optional[str] = None):
        record = self.hub.plugin_runtime.install_from_catalog(plugin_id, ref=ref)
        print(f"\n[OK] Installed {record.id} v{record.version}")
        print(f"     Runtime: {record.runtime_path}\n")

    async def check_updates(self, plugin_id: Optional[str] = None):
        updates = await self.hub.plugin_runtime.check_updates(plugin_id)
        if not updates:
            print("\nNo git-based plugins found.\n")
            return
        available = [u for u in updates if u.get("update_available")]
        print("\nPlugin update status:")
        for entry in updates:
            status = "update" if entry.get("update_available") else "current"
            auto = "auto" if entry.get("auto_update") else "manual"
            print(
                f"  - {entry.get('id')} ({status}, {auto}) "
                f"{entry.get('current_commit')} -> {entry.get('latest_commit')}"
            )
        if available:
            print(f"\nUpdates available: {len(available)}\n")
        else:
            print("\nAll plugins are current.\n")

    async def update_plugins(
        self,
        plugin_id: Optional[str] = None,
        auto_only: bool = False,
        check_only: bool = False,
    ):
        if check_only:
            await self.check_updates(plugin_id)
            return
        results = await self.hub.plugin_runtime.update_plugins(
            plugin_id=plugin_id, respect_auto_update=auto_only
        )
        if not results:
            print("\nNo updates applied.\n")
            return
        print("\nUpdated plugins:")
        for record in results:
            print(f"  - {record.get('id')} v{record.get('version')}")
            print(f"    runtime: {record.get('runtime', {}).get('path')}")
        print("")

    def describe(self, plugin_id: str):
        details = self.hub.plugin_runtime.describe_plugin(plugin_id)
        if details is None:
            print(f"\n[ERROR] Plugin {plugin_id} is not running.\n")
            return
        print(json.dumps(details, indent=2))

    async def start(self, plugin_id: str, detach: bool = False):
        process = await self.hub.plugin_runtime.start_plugin(plugin_id)
        if detach:
            print(f"\n[OK] Started {plugin_id} (PID {process.process.pid})\n")
            return
        print(f"\n[OK] Started {plugin_id}. Press Ctrl+C to stop.\n")
        try:
            await process.process.wait()
        except KeyboardInterrupt:
            await self.hub.plugin_runtime.stop_plugin(plugin_id)

    async def stop(self, plugin_id: str):
        await self.hub.plugin_runtime.stop_plugin(plugin_id)
        print(f"\n[OK] Stopped {plugin_id}\n")

    async def invoke_command(
        self, plugin_id: str, command: str, raw_args: Optional[str]
    ):
        args = self._parse_json(raw_args, "args")
        if args is None:
            return
        result = await self.hub.plugin_runtime.invoke_command(
            plugin_id, command, args=args
        )
        print(json.dumps(result, indent=2))

    async def run_job(self, plugin_id: str, job_id: str, raw_payload: Optional[str]):
        payload = self._parse_json(raw_payload, "payload")
        if payload is None:
            return
        result = await self.hub.plugin_runtime.run_job(
            plugin_id, job_id, payload=payload
        )
        print(json.dumps(result, indent=2))


async def main():
    # Single-process tray by default; disable with --no-tray or AAS_DISABLE_TRAY
    inline_tray = True
    if os.getenv("AAS_DISABLE_TRAY", "").lower() in {"1", "true", "yes", "on"}:
        inline_tray = False
    if "--no-tray" in sys.argv:
        inline_tray = False
        sys.argv = [a for a in sys.argv if a != "--no-tray"]
    cli_mode = len(sys.argv) > 1

    tray_state = {"icon": None}
    runtime_service_context: dict[str, Any] = {
        "toggles": None,
        "hub": None,
        "defaults": {},
        "estimator": None,
    }

    def create_inline_tray_icon():
        """Create a lightweight tray icon for inline mode."""
        if Image is None or ImageDraw is None:
            return None
        size = 64
        img = Image.new("RGBA", (size, size), color=(0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse([0, 0, size - 1, size - 1], fill=(67, 56, 202))
        margin = int(size * 0.15)
        letter_width = size - (2 * margin)
        letter_height = int(size * 0.7)
        top = int(size * 0.15)
        left = margin
        peak_x = size // 2
        left_bottom = (left, top + letter_height)
        right_bottom = (left + letter_width, top + letter_height)
        draw.polygon([(peak_x, top), left_bottom, right_bottom], fill="white")
        inner_offset = int(size * 0.12)
        draw.polygon(
            [
                (peak_x, top + int(inner_offset * 1.5)),
                (left_bottom[0] + inner_offset, left_bottom[1] - inner_offset),
                (right_bottom[0] - inner_offset, right_bottom[1] - inner_offset),
            ],
            fill=(67, 56, 202),
        )
        bar_y = top + int(letter_height * 0.6)
        bar_thickness = int(size * 0.08)
        bar_left = left + int(letter_width * 0.25)
        bar_right = left + int(letter_width * 0.75)
        draw.rectangle(
            [bar_left, bar_y, bar_right, bar_y + bar_thickness], fill="white"
        )
        return img

    def start_inline_tray(loop: asyncio.AbstractEventLoop):
        """Start tray UI in a background thread within the same process."""
        if pystray is None:
            logger.warning(
                "Tray UI unavailable (missing pystray/Pillow); continuing without tray UI."
            )
            return None
        if os.getenv("WSL_DISTRO_NAME"):
            logger.info(
                "Tray skipped: WSL environment detected (no native system tray)."
            )
            return None
        if os.name != "nt":
            if not os.getenv("DISPLAY"):
                logger.info("Tray skipped: no system tray detected (DISPLAY unset).")
                return None

        icon_img = create_inline_tray_icon()
        if not icon_img:
            logger.warning("Inline tray icon could not be created; skipping tray UI.")
            return None

        repo_root = Path(__file__).resolve().parent
        automation_model = InlineAutomationTrayModel(repo_root)

        def _flex_state(force: bool = False) -> dict[str, Any]:
            return automation_model.get_state(force=force)

        def _notify(title: str, text: str, timeout_ms: int = 2200) -> None:
            try:
                icon = tray_state.get("icon")
                if icon is not None:
                    icon.BalloonTipTitle = title
                    icon.BalloonTipText = text
                    icon.ShowBalloonTip(timeout_ms)
            except Exception:
                pass

        def _format_task_state(raw: str) -> str:
            normalized = (raw or "").strip().lower()
            if not normalized:
                return "?"
            if normalized == "ready":
                return "Rdy"
            if normalized == "running":
                return "Run"
            if normalized == "disabled":
                return "Off"
            if normalized == "queued":
                return "Q"
            if normalized == "missing":
                return "-"
            if normalized == "present":
                return "P"
            return raw[:6]

        def _task_summary(state: dict[str, Any]) -> str:
            tasks = state.get("tasks") or {}
            if not tasks:
                return "n/a"
            steady = _format_task_state(tasks.get("AAS_CP56_SteadyMatrix_15m", ""))
            observe = _format_task_state(tasks.get("AAS_CP56_ObserveLoop_5m", ""))
            dispatch = _format_task_state(tasks.get("AAS_CP56_DispatchOnly_20m", ""))
            return f"S:{steady} O:{observe} D:{dispatch}"

        def _automation_status_line_1(_item=None) -> str:
            state = _flex_state()
            return f"CP5 {state.get('cp5', '?/?/?')} | CP6 {state.get('cp6', '?/?/?')}"

        def _automation_status_line_2(_item=None) -> str:
            state = _flex_state()
            strict = state.get("strict", "unknown")
            tasks = _task_summary(state)
            return f"Strict {strict} | Tasks {tasks}"

        def _automation_status_line_3(_item=None) -> str:
            state = _flex_state()
            return f"Last non-zero {state.get('last_nonzero', 'none')}"

        def _automation_available(_item=None) -> bool:
            return bool(_flex_state().get("can_control"))

        def _service_toggles_available(_item=None) -> bool:
            return runtime_service_context.get("toggles") is not None

        def _service_enabled(service_id: str, default: bool = True) -> bool:
            toggles = runtime_service_context.get("toggles")
            if toggles is None:
                return default
            try:
                return bool(toggles.is_enabled(service_id))
            except Exception:
                return default

        def _service_badge(enabled: bool) -> str:
            return "On" if enabled else "Off"

        def _service_savings(service_id: str) -> tuple[float, float]:
            estimator = runtime_service_context.get("estimator")
            toggles = runtime_service_context.get("toggles")
            if estimator is None or toggles is None:
                return 0.0, 0.0
            try:
                enabled_map = toggles.snapshot()
                savings = estimator.estimate_savings(enabled_map)
                row = savings.get(service_id) or {}
                return (
                    float(row.get("estimated_cpu_pct", 0.0)),
                    float(row.get("estimated_ram_mb", 0.0)),
                )
            except Exception:
                return 0.0, 0.0

        def _service_item_label(service_id: str, base_label: str) -> str:
            if not _service_enabled(service_id, True):
                return f"{base_label} (paused)"
            cpu_pct, ram_mb = _service_savings(service_id)
            if cpu_pct <= 0.0 and ram_mb <= 0.0:
                return f"{base_label} (est n/a)"
            return f"{base_label} (~{cpu_pct:.1f}% CPU / {ram_mb:.1f} MB)"

        def _service_status_line(_item=None) -> str:
            batch = _service_badge(_service_enabled("batch_auto_monitor", True))
            github = _service_badge(_service_enabled("github_loop", True))
            wsb = _service_badge(_service_enabled("ws_broadcaster", True))
            maint = _service_badge(_service_enabled("maintenance_loop", True))
            return f"Services Batch:{batch} GitHub:{github} WS:{wsb} Maint:{maint}"

        def _resource_saver_line(_item=None) -> str:
            ids = (
                "batch_auto_monitor",
                "github_loop",
                "ws_broadcaster",
                "maintenance_loop",
            )
            enabled_count = sum(
                1 for service_id in ids if _service_enabled(service_id, True)
            )
            if enabled_count == 0:
                return "Resource Saver: ON"
            return "Resource Saver: OFF"

        def _persist_batch_toggle(enabled: bool) -> None:
            hub_obj = runtime_service_context.get("hub")
            if hub_obj is None:
                return
            hub_obj.config.batch_auto_monitor = enabled
            try:
                from core.db_repositories import ConfigRepository

                with hub_obj.db.get_session() as session:
                    ConfigRepository.set(
                        session,
                        "batch_auto_monitor",
                        enabled,
                        value_type="bool",
                    )
            except Exception as exc:
                logger.warning(f"Failed to persist batch monitor toggle: {exc}")

        def _set_service_enabled(
            service_id: str,
            label: str,
            enabled: bool,
            *,
            persist_batch: bool = False,
            notify: bool = True,
        ) -> bool:
            toggles = runtime_service_context.get("toggles")
            if toggles is None:
                if notify:
                    _notify("AAS Hub", "Background service toggles not ready yet.")
                return False
            try:
                toggles.set_enabled(service_id, bool(enabled))
                if persist_batch and service_id == "batch_auto_monitor":
                    _persist_batch_toggle(bool(enabled))
                if notify:
                    state_word = "enabled" if enabled else "paused"
                    _notify("AAS Hub", f"{label} {state_word}.")
                logger.info(f"Tray toggle: {service_id} -> {enabled}")
                return True
            except Exception as exc:
                logger.warning(f"Failed to set {service_id}: {exc}")
                if notify:
                    _notify("AAS Hub", f"Failed to toggle {label}.")
                return False

        def _toggle_service(service_id: str, label: str, persist_batch: bool = False):
            current = _service_enabled(service_id, True)
            _set_service_enabled(
                service_id,
                label,
                not current,
                persist_batch=persist_batch,
                notify=True,
            )

        def _pause_background_services(_icon=None, _item=None) -> None:
            _set_service_enabled(
                "batch_auto_monitor",
                "Batch auto monitor",
                False,
                persist_batch=True,
                notify=False,
            )
            _set_service_enabled(
                "github_loop",
                "GitHub loop",
                False,
                notify=False,
            )
            _set_service_enabled(
                "ws_broadcaster",
                "WebSocket broadcaster",
                False,
                notify=False,
            )
            _set_service_enabled(
                "maintenance_loop",
                "Maintenance loop",
                False,
                notify=False,
            )
            _notify("AAS Hub", "Resource Saver enabled. Background services paused.")

        def _resume_background_services(_icon=None, _item=None) -> None:
            defaults = runtime_service_context.get("defaults") or {}
            _set_service_enabled(
                "batch_auto_monitor",
                "Batch auto monitor",
                bool(defaults.get("batch_auto_monitor", True)),
                persist_batch=True,
                notify=False,
            )
            _set_service_enabled(
                "github_loop",
                "GitHub loop",
                bool(defaults.get("github_loop", True)),
                notify=False,
            )
            _set_service_enabled(
                "ws_broadcaster",
                "WebSocket broadcaster",
                bool(defaults.get("ws_broadcaster", True)),
                notify=False,
            )
            _set_service_enabled(
                "maintenance_loop",
                "Maintenance loop",
                bool(defaults.get("maintenance_loop", True)),
                notify=False,
            )
            _notify("AAS Hub", "Background services restored to defaults.")

        def _toggle_batch_service(_icon=None, _item=None) -> None:
            _toggle_service(
                "batch_auto_monitor", "Batch auto monitor", persist_batch=True
            )

        def _toggle_github_service(_icon=None, _item=None) -> None:
            _toggle_service("github_loop", "GitHub loop")

        def _toggle_ws_service(_icon=None, _item=None) -> None:
            _toggle_service("ws_broadcaster", "WebSocket broadcaster")

        def _toggle_maintenance_service(_icon=None, _item=None) -> None:
            _toggle_service("maintenance_loop", "Maintenance loop")

        def _mission_control_available(_item=None) -> bool:
            return _resolve_mission_control_exe() is not None

        def _open_automation_logs(_icon=None, _item=None) -> None:
            logs_dir = repo_root / "artifacts" / "automation"
            logs_dir.mkdir(parents=True, exist_ok=True)
            try:
                if os.name == "nt":
                    os.startfile(str(logs_dir))  # type: ignore[attr-defined]
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(logs_dir)])
                else:
                    subprocess.Popen(["xdg-open", str(logs_dir)])
            except Exception as exc:
                logger.warning(f"Failed to open automation logs folder: {exc}")

        def _launch_powershell(script_name: str, args: list[str], label: str) -> None:
            state = _flex_state(force=True)
            ps_host = state.get("powershell")
            if not ps_host:
                _notify("AAS Hub", "PowerShell not available for automation control.")
                return

            script_path = repo_root / "scripts" / "governance" / script_name
            if not script_path.exists():
                _notify("AAS Hub", f"Missing script: {script_name}")
                return

            command = [
                str(ps_host),
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script_path),
                *args,
            ]
            creation_flags = 0
            if os.name == "nt":
                creation_flags = (
                    getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    | getattr(subprocess, "DETACHED_PROCESS", 0)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                )

            try:
                subprocess.Popen(
                    command,
                    cwd=str(repo_root),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=creation_flags,
                )
                _notify("AAS Hub", f"{label} started.")
            except Exception as exc:
                logger.warning(f"Failed to start automation command ({label}): {exc}")
                _notify("AAS Hub", f"Failed to start: {label}")

        def _run_matrix_once(_icon=None, _item=None) -> None:
            _launch_powershell(
                "cp56_flex_scheduled_run.ps1",
                ["-Mode", "matrix"],
                "CP56 matrix run",
            )

        def _run_observe_once(_icon=None, _item=None) -> None:
            _launch_powershell(
                "cp56_flex_scheduled_run.ps1",
                ["-Mode", "loop", "-Profile", "observe"],
                "CP56 observe run",
            )

        def _run_dispatch_once(_icon=None, _item=None) -> None:
            _launch_powershell(
                "cp56_flex_scheduled_run.ps1",
                [
                    "-Mode",
                    "loop",
                    "-Profile",
                    "dispatch-only",
                    "-SkipStrictBaseline",
                    "-SkipPostVerify",
                ],
                "CP56 dispatch-only run",
            )

        def _install_presets(_icon=None, _item=None) -> None:
            _launch_powershell(
                "install_cp56_flex_presets.ps1",
                [],
                "CP56 preset install",
            )

        def _install_presets_logon(_icon=None, _item=None) -> None:
            _launch_powershell(
                "install_cp56_flex_presets.ps1",
                ["-AtLogon"],
                "CP56 preset install (+logon)",
            )

        def _remove_presets(_icon=None, _item=None) -> None:
            _launch_powershell(
                "install_cp56_flex_presets.ps1",
                ["-Remove"],
                "CP56 preset remove",
            )

        def _refresh_automation_now(_icon=None, _item=None) -> None:
            state = _flex_state(force=True)
            _notify(
                "AAS Hub",
                f"Refreshed: CP6 {state.get('cp6', '?/?/?')} | Strict {state.get('strict', 'unknown')}",
                timeout_ms=1800,
            )

        def open_dashboard(icon, item):
            try:
                webbrowser.open("http://localhost:8000")
            except Exception as e:
                logger.warning(f"Failed to open dashboard: {e}")

        def open_mission_control(icon, item):
            if not _launch_mission_control():
                logger.warning(
                    "Mission Control executable not found. Set AAS_MISSION_CONTROL_EXE to override."
                )

        def restart_tray(icon, item):
            current = tray_state.get("icon")
            if current is not None:
                try:
                    current.stop()
                except Exception as exc:
                    logger.warning(f"Failed to stop tray icon: {exc}")
            try:
                start_inline_tray(loop)
            except Exception as exc:
                logger.warning(f"Failed to restart tray: {exc}")

        def quit_hub(icon, item):
            logger.info("Inline tray quit requested; terminating Hub.")
            os._exit(0)

        automation_menu = pystray.MenuItem(
            "Automation Center",
            pystray.Menu(
                pystray.MenuItem(_automation_status_line_1, None, enabled=False),
                pystray.MenuItem(_automation_status_line_2, None, enabled=False),
                pystray.MenuItem(_automation_status_line_3, None, enabled=False),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "Run Matrix Once (steady,observe,cp6-pulse)",
                    _run_matrix_once,
                    visible=_automation_available,
                ),
                pystray.MenuItem(
                    "Run Observe Once",
                    _run_observe_once,
                    visible=_automation_available,
                ),
                pystray.MenuItem(
                    "Run Dispatch-Only Once",
                    _run_dispatch_once,
                    visible=_automation_available,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "Install Preset Schedulers",
                    _install_presets,
                    visible=_automation_available,
                ),
                pystray.MenuItem(
                    "Install Presets (+AtLogon)",
                    _install_presets_logon,
                    visible=_automation_available,
                ),
                pystray.MenuItem(
                    "Remove Preset Schedulers",
                    _remove_presets,
                    visible=_automation_available,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Open Automation Logs", _open_automation_logs),
                pystray.MenuItem("Refresh Smart Status", _refresh_automation_now),
            ),
        )

        background_services_menu = pystray.MenuItem(
            "Background Services",
            pystray.Menu(
                pystray.MenuItem(_service_status_line, None, enabled=False),
                pystray.MenuItem(_resource_saver_line, None, enabled=False),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "Enable Resource Saver (Pause All)",
                    _pause_background_services,
                    enabled=_service_toggles_available,
                ),
                pystray.MenuItem(
                    "Restore Service Defaults",
                    _resume_background_services,
                    enabled=_service_toggles_available,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    lambda _item: _service_item_label(
                        "batch_auto_monitor", "Batch Auto Monitor"
                    ),
                    _toggle_batch_service,
                    enabled=_service_toggles_available,
                    checked=lambda _item: _service_enabled("batch_auto_monitor", True),
                ),
                pystray.MenuItem(
                    lambda _item: _service_item_label(
                        "github_loop", "GitHub Poll/Analyze Loop"
                    ),
                    _toggle_github_service,
                    enabled=_service_toggles_available,
                    checked=lambda _item: _service_enabled("github_loop", True),
                ),
                pystray.MenuItem(
                    lambda _item: _service_item_label(
                        "ws_broadcaster", "WebSocket Broadcaster"
                    ),
                    _toggle_ws_service,
                    enabled=_service_toggles_available,
                    checked=lambda _item: _service_enabled("ws_broadcaster", True),
                ),
                pystray.MenuItem(
                    lambda _item: _service_item_label(
                        "maintenance_loop", "Workspace Maintenance Loop"
                    ),
                    _toggle_maintenance_service,
                    enabled=_service_toggles_available,
                    checked=lambda _item: _service_enabled("maintenance_loop", True),
                ),
            ),
        )

        menu = pystray.Menu(
            pystray.MenuItem("Open Dashboard", open_dashboard),
            pystray.MenuItem(
                "Open Mission Control",
                open_mission_control,
                visible=_mission_control_available,
            ),
            automation_menu,
            background_services_menu,
            pystray.MenuItem("Restart Tray", restart_tray),
            pystray.MenuItem("Quit Hub", quit_hub),
        )
        tray_icon = pystray.Icon("AAS Hub", icon_img, "AAS Hub", menu)
        tray_state["icon"] = tray_icon

        def run_icon():
            try:
                tray_icon.run()
            except Exception as e:
                logger.warning(f"Inline tray terminated: {e}")

        thread = threading.Thread(target=run_icon, daemon=True)
        thread.start()
        logger.info("Inline tray started (single-process mode).")
        return tray_icon

    # Configure logging (console + rotating file)
    log_file = Path("artifacts/hub.log")
    try:
        # If log file is locked, fall back to a unique name
        test_handle = open(log_file, "a", encoding="utf-8")
        test_handle.close()
    except Exception:
        log_file = Path(f"artifacts/hub_{int(time.time())}.log")
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger.remove()
    log_format = "{time:YYYY-MM-DD HH:mm:ss} | {level:<8} | {message}"
    logger.add(sys.stderr, level="INFO", format=log_format, enqueue=True)
    logger.add(
        log_file,
        rotation="10 MB",
        retention="10 days",
        level="DEBUG",
        format=log_format,
        enqueue=True,
    )

    logger.info("Initializing Aaroneous Automation Suite (AAS) Hub...")

    # 1. Load Resilient Configuration
    try:
        config = load_config()
    except Exception:
        logger.critical("Failed to load configuration. Hub cannot start.")
        return

    # 1a. Preflight checks (ports, dependencies, workspace hygiene)
    web_host = os.getenv("AAS_WEB_HOST", "0.0.0.0")
    try:
        web_port = int(os.getenv("AAS_WEB_PORT", "8000"))
    except ValueError:
        web_port = 8000
    preflight = run_preflight(
        config=config, workspace_root=Path.cwd(), web_host=web_host, web_port=web_port
    )
    preflight.log()
    if os.getenv("AAS_FORCE_PYTHON"):
        preflight.needs_reexec = False

    if (
        preflight.needs_reexec
        and preflight.preferred_python
        and not cli_mode
        and not os.getenv("AAS_PREFLIGHT_REEXEC")
    ):
        try:
            new_env = os.environ.copy()
            new_env["AAS_PREFLIGHT_REEXEC"] = "1"
            python_path = str(preflight.preferred_python)
            logger.info(f"Re-launching Hub with workspace Python at {python_path}")
            os.execve(python_path, [python_path] + sys.argv, new_env)
        except Exception as e:
            logger.warning(
                f"Preflight re-launch with workspace Python failed, continuing: {e}"
            )
    if preflight.issues:
        logger.critical("Startup blocked by preflight issues; resolve above and retry.")
        return
    web_host = preflight.web_host
    web_port = preflight.web_port
    config.ipc_port = preflight.ipc_port
    resolved_ipc_ports = preflight.ipc_ports

    # Align runtime env with resolved ports so internal checks hit the active API.
    os.environ["AAS_WEB_HOST"] = str(web_host)
    os.environ["AAS_WEB_PORT"] = str(web_port)
    os.environ["AAS_IPC_PORT"] = str(preflight.ipc_port)

    # Start local NATS if configured and reachable on localhost.
    ensure_nats_running(config=config, workspace_root=Path.cwd())

    def _write_runtime_metadata(host: str, port: int) -> None:
        try:
            runtime_file = Path("artifacts/runtime.json")
            runtime_file.parent.mkdir(parents=True, exist_ok=True)
            runtime = {
                "web_host": host,
                "web_port": port,
                "ws_url": f"ws://{host}:{port}/ws/events",
                "ipc_ports": resolved_ipc_ports,
                "ipc_port": preflight.ipc_port,
                "venv": sys.executable,
                "env": {
                    "AAS_WEB_HOST": os.getenv("AAS_WEB_HOST"),
                    "AAS_WEB_PORT": os.getenv("AAS_WEB_PORT"),
                    "AAS_GRPC_PORT": os.getenv("AAS_GRPC_PORT"),
                },
                "llm_routing": {
                    "status": os.getenv("AAS_LLM_ROUTE_STATUS"),
                    "reason": os.getenv("AAS_LLM_ROUTE_REASON"),
                    "cpu": os.getenv("AAS_LLM_ROUTE_CPU"),
                    "memory": os.getenv("AAS_LLM_ROUTE_MEMORY"),
                    "gpu": os.getenv("AAS_LLM_ROUTE_GPU"),
                    "gpu_memory": os.getenv("AAS_LLM_ROUTE_GPU_MEMORY"),
                },
                "pid_file": str(Path("artifacts/hub.pid").resolve()),
            }
            runtime_file.write_text(json.dumps(runtime, indent=2), encoding="utf-8")
        except Exception as e:
            logger.warning(f"Failed to write runtime metadata: {e}")

    # 1c. Persist runtime metadata for discovery (tray/dashboard/tests)
    _write_runtime_metadata(web_host, web_port)

    def _update_web_runtime(host: str, port: int) -> None:
        os.environ["AAS_WEB_HOST"] = str(host)
        os.environ["AAS_WEB_PORT"] = str(port)
        _write_runtime_metadata(host, port)

    # 1b. Single-instance guard + PID file for unified start/stop tooling
    def _pid_alive(pid: int) -> bool:
        try:
            if os.name == "nt":
                # Windows-specific check
                import ctypes

                PROCESS_QUERY_INFORMATION = 0x0400
                PROCESS_VM_READ = 0x0010
                handle = ctypes.windll.kernel32.OpenProcess(
                    PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid
                )
                if handle == 0:
                    return False
                ctypes.windll.kernel32.CloseHandle(handle)
                return True
            else:
                os.kill(pid, 0)
                return True
        except Exception:
            return False

    pid_file = Path("artifacts/hub.pid")
    if pid_file.exists():
        try:
            existing = int(pid_file.read_text(encoding="utf-8").strip())
            if existing and existing != os.getpid() and _pid_alive(existing):
                if cli_mode:
                    logger.info(
                        f"Hub already running (PID {existing}); proceeding in CLI-only mode."
                    )
                else:
                    logger.critical(
                        f"Another Hub appears to be running (PID {existing}); aborting startup."
                    )
                    # Auto-recovery: if it's a stale PID file, we'll overwrite it later
                    # but if it's actually alive, we must stop.
                    return
        except Exception:
            # Corrupt PID file, safe to ignore and overwrite
            pass

    # Register cleanup handlers for PID file
    def cleanup_pid_file():
        try:
            current_pid = str(os.getpid())
            if (
                pid_file.exists()
                and pid_file.read_text(encoding="utf-8").strip() == current_pid
            ):
                pid_file.unlink()
                logger.debug("Cleaned up PID file")
        except Exception as e:
            logger.warning(f"Failed to clean up PID file: {e}")

    shutdown_event = asyncio.Event()
    shutdown_state = {"requested": False, "allow_graceful": False}
    loop = asyncio.get_running_loop()

    def signal_handler(signum, frame):
        if shutdown_state["requested"]:
            return
        shutdown_state["requested"] = True
        logger.info(f"Received signal {signum}, initiating shutdown...")
        if shutdown_state["allow_graceful"]:
            loop.call_soon_threadsafe(shutdown_event.set)
            return
        cleanup_pid_file()
        sys.exit(0)

    # Register cleanup on normal exit and signals
    atexit.register(cleanup_pid_file)
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        pid_file.write_text(str(os.getpid()), encoding="utf-8")
        logger.debug(f"Wrote PID file to {pid_file}")
    except Exception as e:
        logger.warning(f"Failed to write PID file: {e}")

    if cli_mode and len(sys.argv) > 1:
        cmd = sys.argv[1].lower()
        task_subcmd = sys.argv[2].lower() if cmd == "task" and len(sys.argv) > 2 else ""
        lightweight_task_cli = cmd in {"board", "blocked"} or (
            cmd == "task" and task_subcmd not in {"mission", "siphon-ui"}
        )
        if lightweight_task_cli:
            from core.task_manager import TaskManager

            task_cli = TaskCLI(TaskManager(config=config), hub=None)

            if cmd == "task":
                if len(sys.argv) < 3:
                    print("\nUsage: python hub.py task <command> [args]")
                    print("\nCommands:")
                    print("  quest <goal> [--priority High] - Accept a high-level goal")
                    print("  decompose <goal> [--priority High] - Alias for quest")
                    print(
                        "  create <title> [--priority High] [--depends AAS-001,AAS-002] [--description 'text']"
                    )
                    print("  start <task_id> [actor_name]")
                    print("  complete <task_id>")
                    print(
                        "  list [--status queued] [--priority High] [--assignee Copilot]"
                    )
                    print("  show <task_id>")
                    print("  available")
                    print("  validate-deps - Validate task dependency graph")
                    print("  mission <context> - Trigger a Mimic's Mission")
                    print("  siphon-ui <exe_path> <target_name> - Mimic an app's UI")
                    print("\n")
                    return

                subcmd = sys.argv[2].lower()
                if subcmd in {"quest", "decompose"}:
                    if len(sys.argv) < 4:
                        print(
                            "\nUsage: python hub.py task decompose <goal> [--priority High]\n"
                        )
                        return
                    goal = sys.argv[3]
                    priority = "Medium"
                    if len(sys.argv) > 5 and sys.argv[4] == "--priority":
                        priority = sys.argv[5]
                    await task_cli.accept_quest(goal, priority)
                elif subcmd == "create":
                    if len(sys.argv) < 4:
                        print(
                            "\nUsage: python hub.py task create <title> [--priority High] [--depends AAS-001]\n"
                        )
                        return

                    title = sys.argv[3]
                    priority = "Medium"
                    depends = None
                    description = None
                    i = 4
                    while i < len(sys.argv):
                        if sys.argv[i] == "--priority" and i + 1 < len(sys.argv):
                            priority = sys.argv[i + 1]
                            i += 2
                        elif sys.argv[i] == "--depends" and i + 1 < len(sys.argv):
                            depends = sys.argv[i + 1]
                            i += 2
                        elif sys.argv[i] == "--description" and i + 1 < len(sys.argv):
                            description = sys.argv[i + 1]
                            i += 2
                        else:
                            i += 1

                    task_cli.create_task(title, priority, depends, description)
                elif subcmd == "start":
                    if len(sys.argv) < 4:
                        print(
                            "\nUsage: python hub.py task start <task_id> [actor_name]\n"
                        )
                        return
                    task_id = sys.argv[3]
                    actor = sys.argv[4] if len(sys.argv) > 4 else "Copilot"
                    task_cli.start_task(task_id, actor)
                elif subcmd == "complete":
                    if len(sys.argv) < 4:
                        print("\nUsage: python hub.py task complete <task_id>\n")
                        return
                    task_id = sys.argv[3]
                    if task_cli.complete_task(task_id):
                        print(f"\n[OK] Task {task_id} marked as Done\n")
                    else:
                        print(
                            f"\n[ERROR] Task {task_id} not found or already completed\n"
                        )
                elif subcmd == "list":
                    status = None
                    priority = None
                    assignee = None
                    i = 3
                    while i < len(sys.argv):
                        if sys.argv[i] == "--status" and i + 1 < len(sys.argv):
                            status = sys.argv[i + 1]
                            i += 2
                        elif sys.argv[i] == "--priority" and i + 1 < len(sys.argv):
                            priority = sys.argv[i + 1]
                            i += 2
                        elif sys.argv[i] == "--assignee" and i + 1 < len(sys.argv):
                            assignee = sys.argv[i + 1]
                            i += 2
                        else:
                            i += 1
                    task_cli.list_tasks(status, priority, assignee)
                elif subcmd == "show":
                    if len(sys.argv) < 4:
                        print("\nUsage: python hub.py task show <task_id>\n")
                        return
                    task_cli.show_task(sys.argv[3])
                elif subcmd == "available":
                    task_cli.available_tasks()
                elif subcmd in {"validate-deps", "validate-dependencies", "deps"}:
                    task_cli.validate_dependencies()
                else:
                    print(f"\n[ERROR] Unknown task command: {subcmd}\n")
                return

            if cmd == "board":
                if not task_cli.task_manager.guild:
                    print("\n[ERROR] Guild board not available\n")
                    return
                _, tasks, _status_map = task_cli.task_manager.guild.parse_board()
                active_tasks = [t for t in tasks if t["status"] == "In Progress"]
                priority_order = {"High": 0, "Medium": 1, "Low": 2}
                active_tasks.sort(key=lambda x: priority_order.get(x["priority"], 3))

                print("\n--- AAS ACTIVE TASK BOARD (In Progress) ---")
                if not active_tasks:
                    print("\n[!] No tasks currently in progress.\n")
                else:
                    current_priority = None
                    for t in active_tasks:
                        if t["priority"] != current_priority:
                            current_priority = t["priority"]
                            print(f"\n[{current_priority.upper()} PRIORITY]")
                            print("-" * 80)
                            print(f"{'ID':<10} | {'Assignee':<12} | {'Title'}")
                            print("-" * 80)

                        assignee = t.get("assignee", "Unassigned")
                        safe_title = _safe_text(t.get("title", ""))
                        print(f"{t['id']:<10} | {assignee:<12} | {safe_title[:60]}")

                print("\n" + "=" * 80)
                done = sum(1 for t in tasks if t["status"] == "Done")
                in_progress = len(active_tasks)
                queued = sum(1 for t in tasks if t["status"] == "queued")
                blocked_tasks = task_cli.task_manager.guild.get_blocked_tasks()
                blocked_count = len(blocked_tasks)
                print(
                    f" Summary: {done} Done | {in_progress} In Progress | {queued} Queued | {blocked_count} Blocked"
                )

                if blocked_tasks:
                    print(f"\n Blocked Tasks ({blocked_count}):")
                    for bt in blocked_tasks[:5]:
                        print(
                            f"   - {bt['id']} waiting on {', '.join(bt['blocking_tasks'])}"
                        )
                    if len(blocked_tasks) > 5:
                        print(f"   ... and {len(blocked_tasks) - 5} more")
                print()
                return

            if cmd == "blocked":
                if not task_cli.task_manager.guild:
                    print("\n[ERROR] Guild board not available\n")
                    return
                blocked_tasks = task_cli.task_manager.guild.get_blocked_tasks()
                if not blocked_tasks:
                    print("\n[OK] No blocked tasks! All dependencies are satisfied.\n")
                    return

                print(f"\n BLOCKED TASKS ({len(blocked_tasks)})")
                print("-" * 80)
                for bt in blocked_tasks:
                    blocking = ", ".join(bt["blocking_tasks"])
                    print(
                        f"\n{bt['id']} [{bt['priority'].upper()}]: {_safe_text(bt.get('title', ''))}"
                    )
                    print(f"   Waiting on: {blocking}")
                print("\n" + "-" * 80)
                print(f"Total: {len(blocked_tasks)} tasks blocked\n")
                return

    # 2. Initialize Manager Hub (Unified access to all managers)
    runtime_service_defaults = {
        "batch_auto_monitor": bool(getattr(config, "batch_auto_monitor", False)),
        "github_loop": True,
        "ws_broadcaster": True,
        "maintenance_loop": True,
    }
    runtime_service_context["defaults"] = dict(runtime_service_defaults)

    runtime_service_toggles = RuntimeServiceToggles(
        Path(
            os.getenv(
                "AAS_RUNTIME_SERVICE_TOGGLES_FILE",
                "artifacts/runtime_service_toggles.json",
            )
        ),
        defaults=runtime_service_defaults,
    )
    runtime_service_context["toggles"] = runtime_service_toggles
    runtime_service_estimator = RuntimeServiceEstimator()
    runtime_service_context["estimator"] = runtime_service_estimator
    if not runtime_service_toggles.is_enabled("batch_auto_monitor"):
        config.batch_auto_monitor = False

    from core.managers import ManagerHub

    hub = ManagerHub.create(config=config)
    setattr(hub, "runtime_service_toggles", runtime_service_toggles)
    setattr(hub, "runtime_service_estimator", runtime_service_estimator)
    runtime_service_context["hub"] = hub

    hive_core_task = None
    if not cli_mode and os.getenv("AAS_HIVE_CORE_ENABLED", "true").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        try:
            hive_core_task = asyncio.create_task(
                hub.hive_core.initialize_hive_network()
            )
        except Exception as exc:
            logger.warning(f"Hive core init failed: {exc}")

    def _env_enabled(name: str, default: str = "true") -> bool:
        return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}

    async def autostart_runtimes() -> None:
        """Start core runtimes that back Mission Control data surfaces."""
        if cli_mode:
            return

        if _env_enabled("AAS_AUTOSTART_PLUGINS"):
            try:
                policy = getattr(
                    hub.config, "plugin_execution_policy", "runtime_prefer"
                )
                policy = str(policy).strip().lower()
                # Always discover manifests for capability registry.
                hub.plugin_manager.ensure_discovered()
                if policy == "runtime_only":
                    allowlist_raw = os.getenv(
                        "AAS_AUTOSTART_PLUGINS_ALLOWLIST", ""
                    ).strip()
                    allowlist = [
                        item.strip()
                        for item in allowlist_raw.split(",")
                        if item.strip()
                    ]
                    if not allowlist:
                        logger.info(
                            "Runtime-only policy active: skipping plugin autostart "
                            "(set AAS_AUTOSTART_PLUGINS_ALLOWLIST)."
                        )
                    else:
                        started = 0
                        for plugin_id in allowlist:
                            try:
                                if hub.plugin_runtime.can_start(plugin_id):
                                    await hub.plugin_runtime.start_plugin(plugin_id)
                                    started += 1
                            except Exception as exc:
                                logger.debug(
                                    f"Runtime plugin autostart failed for {plugin_id}: {exc}"
                                )
                        logger.info(f"Plugin runtime autostarted ({started} plugins).")
                else:
                    await hub.plugin_manager.start_all()
                    logger.info("Plugin manager autostarted.")
            except Exception as exc:
                logger.warning(f"Plugin autostart failed: {exc}")

        if _env_enabled("AAS_AUTOSTART_LOCAL_AGENT"):
            try:
                result = hub.local_agent.start()
                if result.get("ok"):
                    logger.info("Local agent host autostarted.")
                else:
                    logger.debug(f"Local agent autostart skipped: {result}")
            except Exception as exc:
                logger.warning(f"Local agent autostart failed: {exc}")

        if _env_enabled("AAS_AUTOSTART_MERLIN"):
            try:
                result = hub.merlin.start()
                if result.get("status") == "running":
                    logger.info("Merlin autostarted.")
                else:
                    logger.debug(f"Merlin autostart response: {result}")
            except Exception as exc:
                logger.warning(f"Merlin autostart failed: {exc}")

    # Log GitHub App env readiness
    missing_env = []
    for var in [
        "GITHUB_APP_ID",
        "GITHUB_APP_INSTALLATION_ID",
        "GITHUB_APP_PRIVATE_KEY",
    ]:
        if not os.getenv(var):
            missing_env.append(var)
    if missing_env:
        logger.warning(f"GitHub App sync env vars missing: {', '.join(missing_env)}")
    # Initialize GitHub integration (webhooks/poller/openai reconcile)
    try:
        from core.github_integration import GitHubIntegration

        hub.github = GitHubIntegration(
            db_path="artifacts/github/github_events.db", ws_manager=hub.ws
        )
    except Exception as e:
        hub.github = None
        logger.warning(f"GitHub integration not initialized: {e}")
    # Git sync helper (manual trigger)
    try:
        from core.git_sync import GitSync

        hub.git_sync = GitSync(repo_path=str(Path.cwd()), ws_manager=hub.ws)
    except Exception as e:
        hub.git_sync = None
        logger.warning(f"Git sync not initialized: {e}")

    await autostart_runtimes()

    # Start hive NATS bridge (NATS <-> event bus) for cross-hive delivery.
    hive_nats_bridge_task = None
    if not cli_mode and os.getenv("AAS_HIVE_NATS_BRIDGE", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        try:
            hive_nats_bridge_task = asyncio.create_task(hub.hive_nats_bridge.run())
        except Exception as exc:
            logger.warning(f"Hive NATS bridge failed to start: {exc}")

    # Start events NATS bridge (aas.events -> in-proc event bus).
    events_nats_bridge_task = None
    if not cli_mode and os.getenv(
        "AAS_EVENTS_NATS_BRIDGE", "false"
    ).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        try:
            events_nats_bridge_task = asyncio.create_task(hub.events_nats_bridge.run())
        except Exception as exc:
            logger.warning(f"Events NATS bridge failed to start: {exc}")

    module_tasks: list[asyncio.Task] = []
    if not cli_mode and os.getenv("AAS_MODULE_HIVES_ENABLED", "true").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        try:
            module_tasks = await hub.module_registry.start_all()
        except Exception as exc:
            logger.warning(f"Module hive startup failed: {exc}")

    # 3. Initialize Task CLI
    task_cli = TaskCLI(hub.tasks, hub=hub)
    plugin_cli = PluginCLI(hub)

    # 3b. Start inline tray if requested (single-process mode)
    if inline_tray:
        try:
            start_inline_tray(asyncio.get_running_loop())
        except Exception as e:
            logger.warning(f"Inline tray failed to start: {e}")

    # Handle CLI commands
    if len(sys.argv) > 1:
        cmd = sys.argv[1].lower()

        # Task management subcommands
        if cmd == "task":
            if len(sys.argv) < 3:
                print("\nUsage: python hub.py task <command> [args]")
                print("\nCommands:")
                print("  quest <goal> [--priority High] - Accept a high-level goal")
                print("  decompose <goal> [--priority High] - Alias for quest")
                print(
                    "  create <title> [--priority High] [--depends AAS-001,AAS-002] [--description 'text']"
                )
                print("  start <task_id> [actor_name]")
                print("  complete <task_id>")
                print("  list [--status queued] [--priority High] [--assignee Copilot]")
                print("  show <task_id>")
                print("  available")
                print("  validate-deps - Validate task dependency graph")
                print("  mission <context> - Trigger a Mimic's Mission")
                print("  siphon-ui <exe_path> <target_name> - Mimic an app's UI")
                print("\n")
                return

            subcmd = sys.argv[2].lower()

            if subcmd in {"quest", "decompose"}:
                if len(sys.argv) < 4:
                    print(
                        "\nUsage: python hub.py task decompose <goal> [--priority High]\n"
                    )
                    return
                goal = sys.argv[3]
                priority = "Medium"
                if len(sys.argv) > 5 and sys.argv[4] == "--priority":
                    priority = sys.argv[5]
                await task_cli.accept_quest(goal, priority)

            elif subcmd == "create":
                if len(sys.argv) < 4:
                    print(
                        "\nUsage: python hub.py task create <title> [--priority High] [--depends AAS-001]\n"
                    )
                    return

                title = sys.argv[3]
                priority = "Medium"
                depends = None
                description = None

                # Parse optional args
                i = 4
                while i < len(sys.argv):
                    if sys.argv[i] == "--priority" and i + 1 < len(sys.argv):
                        priority = sys.argv[i + 1]
                        i += 2
                    elif sys.argv[i] == "--depends" and i + 1 < len(sys.argv):
                        depends = sys.argv[i + 1]
                        i += 2
                    elif sys.argv[i] == "--description" and i + 1 < len(sys.argv):
                        description = sys.argv[i + 1]
                        i += 2
                    else:
                        i += 1

                task_cli.create_task(title, priority, depends, description)

            elif subcmd == "start":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py task start <task_id> [actor_name]\n")
                    return
                task_id = sys.argv[3]
                actor = sys.argv[4] if len(sys.argv) > 4 else "Copilot"
                task_cli.start_task(task_id, actor)

            elif subcmd == "complete":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py task complete <task_id>\n")
                    return
                task_id = sys.argv[3]
                if task_cli.complete_task(task_id):
                    print(f"\n[OK] Task {task_id} marked as Done\n")
                else:
                    print(f"\n[ERROR] Task {task_id} not found or already completed\n")

            elif subcmd == "list":
                status = None
                priority = None
                assignee = None

                i = 3
                while i < len(sys.argv):
                    if sys.argv[i] == "--status" and i + 1 < len(sys.argv):
                        status = sys.argv[i + 1]
                        i += 2
                    elif sys.argv[i] == "--priority" and i + 1 < len(sys.argv):
                        priority = sys.argv[i + 1]
                        i += 2
                    elif sys.argv[i] == "--assignee" and i + 1 < len(sys.argv):
                        assignee = sys.argv[i + 1]
                        i += 2
                    else:
                        i += 1

                task_cli.list_tasks(status, priority, assignee)

            elif subcmd == "show":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py task show <task_id>\n")
                    return
                task_id = sys.argv[3]
                task_cli.show_task(task_id)

            elif subcmd == "available":
                task_cli.available_tasks()

            elif subcmd in {"validate-deps", "validate-dependencies", "deps"}:
                task_cli.validate_dependencies()

            elif subcmd == "mission":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py task mission <context>\n")
                    return
                context = sys.argv[3]
                await task_cli.run_mission(context)

            elif subcmd == "siphon-ui":
                if len(sys.argv) < 5:
                    print(
                        "\nUsage: python hub.py task siphon-ui <exe_path> <target_name>\n"
                    )
                    return
                exe_path = sys.argv[3]
                target_name = sys.argv[4]
                await task_cli.siphon_ui(exe_path, target_name)

            else:
                print(f"\n[ERROR] Unknown task command: {subcmd}\n")

            return

        if cmd in {"plugin", "plugins"}:
            if len(sys.argv) < 3:
                print("\nUsage: python hub.py plugins <command> [args]")
                print("\nCommands:")
                print("  list")
                print("  catalog")
                print("  install <plugin_id> [git_url] [--ref <ref>]")
                print("  start <plugin_id> [--detach]")
                print("  stop <plugin_id>")
                print("  describe <plugin_id>")
                print('  command <plugin_id> <command> [--args \'{"key":"value"}\']')
                print('  job <plugin_id> <job_id> [--payload \'{"key":"value"}\']')
                print("  update [plugin_id] [--auto] [--check]")
                print(
                    '  schedule add <plugin_id> <job_id> <interval_sec> [--payload \'{"key":"value"}\']'
                )
                print("  schedule start")
                print("  schedule stop")
                print("\n")
                return

            subcmd = sys.argv[2].lower()

            if subcmd == "list":
                plugin_cli.list_installed()
            elif subcmd == "catalog":
                plugin_cli.list_catalog()
            elif subcmd == "install":
                if len(sys.argv) < 4:
                    print(
                        "\nUsage: python hub.py plugins install <plugin_id> [git_url] [--ref <ref>]\n"
                    )
                    return
                plugin_id = sys.argv[3]
                spec = None
                if len(sys.argv) >= 5 and not sys.argv[4].startswith("--"):
                    spec = sys.argv[4]
                ref = None
                if "--ref" in sys.argv[4:]:
                    ref_index = sys.argv.index("--ref")
                    if ref_index + 1 < len(sys.argv):
                        ref = sys.argv[ref_index + 1]
                if spec:
                    install_ref = ref or "main"
                    if spec.startswith("git+") and "@" in spec:
                        spec, install_ref = spec.rsplit("@", 1)
                    plugin_cli.install_git(plugin_id, spec, install_ref)
                else:
                    plugin_cli.install_from_catalog(plugin_id, ref=ref)
            elif subcmd == "start":
                if len(sys.argv) < 4:
                    print(
                        "\nUsage: python hub.py plugins start <plugin_id> [--detach]\n"
                    )
                    return
                plugin_id = sys.argv[3]
                detach = "--detach" in sys.argv[4:]
                await plugin_cli.start(plugin_id, detach=detach)
            elif subcmd == "stop":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py plugins stop <plugin_id>\n")
                    return
                plugin_id = sys.argv[3]
                await plugin_cli.stop(plugin_id)
            elif subcmd == "describe":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py plugins describe <plugin_id>\n")
                    return
                plugin_id = sys.argv[3]
                plugin_cli.describe(plugin_id)
            elif subcmd == "command":
                if len(sys.argv) < 5:
                    print(
                        '\nUsage: python hub.py plugins command <plugin_id> <command> [--args \'{"key":"value"}\']\n'
                    )
                    return
                plugin_id = sys.argv[3]
                command = sys.argv[4]
                raw_args = None
                if "--args" in sys.argv[5:]:
                    args_index = sys.argv.index("--args")
                    if args_index + 1 < len(sys.argv):
                        raw_args = sys.argv[args_index + 1]
                await plugin_cli.invoke_command(plugin_id, command, raw_args)
            elif subcmd == "job":
                if len(sys.argv) < 5:
                    print(
                        '\nUsage: python hub.py plugins job <plugin_id> <job_id> [--payload \'{"key":"value"}\']\n'
                    )
                    return
                plugin_id = sys.argv[3]
                job_id = sys.argv[4]
                raw_payload = None
                if "--payload" in sys.argv[5:]:
                    payload_index = sys.argv.index("--payload")
                    if payload_index + 1 < len(sys.argv):
                        raw_payload = sys.argv[payload_index + 1]
                await plugin_cli.run_job(plugin_id, job_id, raw_payload)
            elif subcmd == "schedule":
                if len(sys.argv) < 4:
                    print(
                        "\nUsage: python hub.py plugins schedule <add|start|stop> [args]\n"
                    )
                    return
                sched_cmd = sys.argv[3].lower()
                if sched_cmd == "add":
                    if len(sys.argv) < 7:
                        print(
                            "\nUsage: python hub.py plugins schedule add "
                            "<plugin_id> <job_id> <interval_sec> "
                            '[--payload \'{"key":"value"}\']\n'
                        )
                        return
                    plugin_id = sys.argv[4]
                    job_id = sys.argv[5]
                    interval = int(sys.argv[6])
                    raw_payload = None
                    if "--payload" in sys.argv[7:]:
                        payload_index = sys.argv.index("--payload")
                        if payload_index + 1 < len(sys.argv):
                            raw_payload = sys.argv[payload_index + 1]
                    payload = plugin_cli._parse_json(raw_payload, "payload")
                    if payload is None:
                        return
                    hub.plugin_runtime.add_scheduled_job(
                        plugin_id, job_id, interval, payload
                    )
                    print(f"\n[OK] Scheduled {plugin_id}:{job_id} every {interval}s\n")
                elif sched_cmd == "start":
                    hub.plugin_runtime.enable_scheduler()
                    print("\n[OK] Plugin scheduler started\n")
                elif sched_cmd == "stop":
                    await hub.plugin_runtime.disable_scheduler()
                    print("\n[OK] Plugin scheduler stopped\n")
                else:
                    print(f"\n[ERROR] Unknown schedule command: {sched_cmd}\n")
            elif subcmd == "update":
                plugin_id = None
                auto_only = "--auto" in sys.argv[3:]
                check_only = "--check" in sys.argv[3:]
                if len(sys.argv) >= 4 and not sys.argv[3].startswith("--"):
                    plugin_id = sys.argv[3]
                await plugin_cli.update_plugins(
                    plugin_id=plugin_id, auto_only=auto_only, check_only=check_only
                )
            else:
                print(f"\n[ERROR] Unknown plugins command: {subcmd}\n")
            return

        # Capability miner shorthand (wraps capability_miner plugin commands)
        if cmd in {"capminer", "capability-miner", "capability_miner"}:
            if len(sys.argv) < 3:
                print("\nUsage: python hub.py capminer <command> [args]")
                print("\nCommands:")
                print("  health")
                print("  scan [--repos Library,Guild] [--include-private] [--max-results 200]")
                print("  suggest [--repos Library,Guild] [--limit 50] [--include-private]")
                print(
                    "  publish [--repos Library,Guild] [--limit 100] [--output artifacts/capability_miner/catalog.json] [--no-register-tools]"
                )
                print("\n")
                return

            subcmd = sys.argv[2].lower()

            def _opt_value(flag: str, default: Optional[str] = None) -> Optional[str]:
                if flag in sys.argv[3:]:
                    idx = sys.argv.index(flag)
                    if idx + 1 < len(sys.argv):
                        return sys.argv[idx + 1]
                return default

            repos_raw = _opt_value("--repos")
            repos = (
                [item.strip() for item in repos_raw.split(",") if item.strip()]
                if repos_raw
                else None
            )

            if subcmd == "health":
                result = await hub.plugin_runtime.invoke_command(
                    "capability_miner", "capability.miner.health", args={}
                )
                print(json.dumps(result, indent=2))
                return

            if subcmd == "scan":
                max_results_raw = _opt_value("--max-results", "500")
                try:
                    max_results = int(max_results_raw or "500")
                except Exception:
                    max_results = 500
                args = {
                    "repos": repos,
                    "include_private": "--include-private" in sys.argv[3:],
                    "max_results": max(1, max_results),
                }
                result = await hub.plugin_runtime.invoke_command(
                    "capability_miner", "capability.miner.scan", args=args
                )
                print(json.dumps(result, indent=2))
                return

            if subcmd == "suggest":
                limit_raw = _opt_value("--limit", "50")
                try:
                    limit = int(limit_raw or "50")
                except Exception:
                    limit = 50
                args = {
                    "repos": repos,
                    "limit": max(1, limit),
                    "include_private": "--include-private" in sys.argv[3:],
                }
                result = await hub.plugin_runtime.invoke_command(
                    "capability_miner", "capability.miner.suggest", args=args
                )
                print(json.dumps(result, indent=2))
                return

            if subcmd == "publish":
                limit_raw = _opt_value("--limit", "100")
                try:
                    limit = int(limit_raw or "100")
                except Exception:
                    limit = 100
                args = {
                    "repos": repos,
                    "limit": max(1, limit),
                    "output_path": _opt_value("--output"),
                    "register_tools": "--no-register-tools" not in sys.argv[3:],
                }
                result = await hub.plugin_runtime.invoke_command(
                    "capability_miner",
                    "capability.miner.publish_catalog",
                    args=args,
                )
                print(json.dumps(result, indent=2))
                return

            print(f"\n[ERROR] Unknown capminer command: {subcmd}\n")
            return

        # Merlin lifecycle management
        if cmd == "merlin":
            if len(sys.argv) < 3:
                print("\nUsage: python hub.py merlin <command>")
                print("Commands: status | start | stop [--force] | restart\n")
                return

            subcmd = sys.argv[2].lower()
            if subcmd == "status":
                status = hub.merlin.status()
                running = "RUNNING" if status.get("running") else "STOPPED"
                print(f"\nMerlin status: {running}")
                print(f"  Available: {status.get('available')}")
                print(f"  PID: {status.get('pid')}")
                print(f"  Runtime Source: {status.get('runtime_source')}")
                print(
                    f"  Health: {status.get('health_ok')} "
                    f"(status={status.get('health_status')}, url={status.get('health_url')})"
                )
                print(f"  Launcher: {status.get('launcher')}")
                print(f"  Log: {status.get('log_file')}\n")
            elif subcmd == "start":
                result = hub.merlin.start()
                if result.get("ok"):
                    state = str(result.get("status") or "")
                    if state == "already_running":
                        print(
                            f"\n[OK] Merlin already running via {result.get('runtime_source')} "
                            f"(PID {result.get('pid')}, {result.get('health_url')})\n"
                        )
                    elif state == "already_running_external":
                        print(
                            f"\n[OK] Merlin already running via external runtime "
                            f"({result.get('health_url')})\n"
                        )
                    else:
                        print(f"\n[OK] Merlin started (PID {result.get('pid')})\n")
                else:
                    print(f"\n[ERROR] Merlin start failed: {result.get('error')}\n")
            elif subcmd == "stop":
                force = "--force" in sys.argv[3:]
                result = hub.merlin.stop(force=force)
                if result.get("ok"):
                    print(f"\n[OK] Merlin stopped (PID {result.get('pid')})\n")
                else:
                    if result.get("status") == "external_running_unmanaged":
                        print(
                            "\n[ERROR] Merlin stop failed: external runtime is healthy but not "
                            f"managed by this pid file ({result.get('health_url')}).\n"
                        )
                    else:
                        print(f"\n[ERROR] Merlin stop failed: {result.get('status')}\n")
            elif subcmd == "restart":
                result = hub.merlin.restart()
                if result.get("ok"):
                    print(f"\n[OK] Merlin restarted (PID {result.get('pid')})\n")
                else:
                    print(f"\n[ERROR] Merlin restart failed: {result.get('error')}\n")
            else:
                print(f"\n[ERROR] Unknown merlin command: {subcmd}\n")
            return

        # Remote access audit and planning
        if cmd == "remote":
            if len(sys.argv) < 3:
                print("\nUsage: python hub.py remote <command> [args]")
                print("Commands:")
                print("  audit [--domain <domain>] [--github] [--github-query <query>]")
                print(
                    "  plan [--domain <domain>] [--github] [--github-query <query>] [--no-mimic]"
                )
                print("\n")
                return

            subcmd = sys.argv[2].lower()
            domain = None
            include_github = False
            github_query = None
            run_mimic = True

            i = 3
            while i < len(sys.argv):
                if sys.argv[i] == "--domain" and i + 1 < len(sys.argv):
                    domain = sys.argv[i + 1]
                    i += 2
                elif sys.argv[i] == "--github":
                    include_github = True
                    i += 1
                elif sys.argv[i] == "--github-query" and i + 1 < len(sys.argv):
                    github_query = sys.argv[i + 1]
                    i += 2
                elif sys.argv[i] == "--no-mimic":
                    run_mimic = False
                    i += 1
                else:
                    i += 1

            if subcmd == "audit":
                report = hub.remote_access.audit(
                    domain=domain,
                    include_github=include_github,
                    github_query=github_query,
                )
                missing = report.get("missing_capabilities", [])
                print("\nREMOTE ACCESS AUDIT")
                print("-" * 80)
                print(f"Domain: {report.get('domain') or '-'}")
                print(f"Missing: {', '.join(missing) if missing else 'None'}")
                redundancy = report.get("redundancy", {})
                print(
                    "Redundancy: desktop="
                    f"{redundancy.get('remote_desktop_redundant')} "
                    f"files={redundancy.get('remote_files_redundant')}"
                )
                print("-" * 80 + "\n")
            elif subcmd == "plan":
                report = hub.remote_access.audit(
                    domain=domain,
                    include_github=include_github,
                    github_query=github_query,
                )
                tasks = hub.remote_access.build_task_plan(report)
                created = []
                for task in tasks:
                    created.append(
                        hub.tasks.add_task(
                            priority=task["priority"],
                            title=task["title"],
                            description=task["description"],
                        )
                    )
                if run_mimic:
                    query = (
                        github_query
                        or "remote access remote desktop reverse proxy oauth"
                    )
                    await hub.mimic.start_mimic_mission(context_query=query)
                print("\nREMOTE ACCESS PLAN")
                print("-" * 80)
                print(f"Tasks created: {len(created)}")
                if created:
                    print(f"Task IDs: {', '.join(created)}")
                print("-" * 80 + "\n")
            else:
                print(f"\n[ERROR] Unknown remote command: {subcmd}\n")
            return

        # Workspace hygiene and health
        if cmd == "workspace":
            from core.workspace_manager import WorkspaceCoordinator

            wc = WorkspaceCoordinator()

            if len(sys.argv) < 3:
                print("\n🧹 Workspace Management\n")
                print("Available commands:")
                print("  report     - Generate workspace health report")
                print("  defrag     - Consolidate build outputs and docs")
                print("  cleanup    - Remove duplicates and temp files")
                print("  diagnose   - Capture diagnostic pack\n")
                print("Usage: python hub.py workspace <command>\n")
                return

            subcmd = sys.argv[2].lower()

            if subcmd == "report":
                report = wc.generate_workspace_report()
                print("\n--- WORKSPACE HEALTH REPORT ---")
                print(f"Health Score: {report['health_score']}")
                print(
                    "Duplicates:   "
                    f"{report['duplicates']['redundant_files']} files "
                    f"({report['duplicates']['wasted_space_mb']} MB)"
                )
                print(
                    "Temp Files:   "
                    f"{report['temp_files']['count']} files "
                    f"({report['temp_files']['wasted_space_mb']} MB)"
                )
                print(
                    "Large Files:  "
                    f"{report['large_files']['count']} "
                    f"(> {report['large_files']['min_size_mb']}MB)"
                )
                print(
                    f"Runaway Bot:  {'YES' if report['runaway_bot_check']['is_runaway'] else 'No'}"
                )
                print("-" * 30 + "\n")
                wc.save_report(report)

            elif subcmd == "defrag":
                results = wc.defrag_workspace(dry_run=False)
                print("\n✓ Defragmentation complete:")
                for r in results:
                    print(f"  - {r}")
                print()

            elif subcmd == "cleanup":
                deleted_dupes = wc.cleanup_duplicates(dry_run=False)
                deleted_temp = wc.cleanup_temp_files(dry_run=False)
                print("\n✓ Cleanup complete:")
                print(f"  - Removed {len(deleted_dupes)} duplicate files")
                print(f"  - Removed {len(deleted_temp)} temporary files\n")

            elif subcmd == "diagnose":
                path = wc.capture_diagnostic_pack()
                print(f"\n✓ Diagnostic pack captured: {path}\n")

            elif subcmd == "audit":
                print("\n🔍 Running AI-Readiness Audit...")
                from core.batch_gen import TaskGenerator

                # Mocking dependencies for audit
                tg = TaskGenerator(None, None, wc)
                suggestions = await tg.suggest_improvements()
                ai_tasks = [s for s in suggestions if s.get("type") == "ai_readiness"]

                if ai_tasks:
                    print(f"Found {len(ai_tasks)} AI-readiness gaps:")
                    for task in ai_tasks:
                        print(f"  - {task['title']}")
                        print(f"    {task['description']}")
                else:
                    print("✓ No AI-readiness gaps found!")
                print()

            elif subcmd == "patch":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py workspace patch <module_name>\n")
                    return
                module_name = sys.argv[3]
                if hub.patch.reload_module(module_name):
                    print(f"\n✓ Successfully patched module: {module_name}\n")
                else:
                    print(f"\n❌ Failed to patch module: {module_name}\n")

            else:
                print(f"\n❌ Unknown workspace command: {subcmd}\n")

            return

        # Game Mode management
        if cmd == "game":
            if len(sys.argv) < 3:
                print("\n🎮 Game Mode Management\n")
                print("Available commands:")
                print(
                    "  enter        - Activate game mode (starts Maelstrom + trainers)"
                )
                print("  exit         - Deactivate game mode (graceful shutdown)")
                print("  toggle       - Toggle game mode on/off")
                print("  status       - Show current game mode status")
                print("  configure    - Show/set game mode configuration\n")
                print("Usage: python hub.py game <command>\n")
                return

            subcmd = sys.argv[2].lower()

            if subcmd == "enter":
                print("\n🎮 Entering Game Mode...")
                success = await hub.game_mode.enter()
                if success:
                    print("✓ Game Mode ACTIVE")
                    status = hub.game_mode.get_status()
                    if status.get("session"):
                        print(
                            f"  Session started: {status['session'].get('started_at', 'now')}"
                        )
                    print("  Maelstrom: starting...")
                    print("  Trainers: enabled\n")
                else:
                    state = hub.game_mode.get_status().get("state", "UNKNOWN")
                    print(f"❌ Failed to enter game mode (current state: {state})\n")

            elif subcmd == "exit":
                print("\n🎮 Exiting Game Mode...")
                success = await hub.game_mode.exit()
                if success:
                    print("✓ Game Mode INACTIVE")
                    print("  Maelstrom: stopped")
                    print("  Trainers: disabled\n")
                else:
                    state = hub.game_mode.get_status().get("state", "UNKNOWN")
                    print(f"❌ Failed to exit game mode (current state: {state})\n")

            elif subcmd == "toggle":
                status = hub.game_mode.get_status()
                current = status.get("state", "INACTIVE")
                print(f"\n🎮 Toggling Game Mode (current: {current})...")
                success = await hub.game_mode.toggle()
                new_status = hub.game_mode.get_status()
                new_state = new_status.get("state", "UNKNOWN")
                print(f"✓ Game Mode now: {new_state}\n")

            elif subcmd == "status":
                status = hub.game_mode.get_status()
                state = status.get("state", "INACTIVE")
                config = status.get("config", {})
                session = status.get("session")

                idle_mode = config.get("idle_mode", "automation_aware")
                idle_timeout = config.get("idle_timeout_minutes", 30)
                timeout_str = (
                    f"{idle_timeout} min ({idle_mode})"
                    if idle_timeout > 0
                    else "disabled"
                )

                print("\n🎮 GAME MODE STATUS")
                print("=" * 50)
                print(f"State:          {state}")
                print(f"Idle Timeout:   {timeout_str}")
                print(
                    f"Auto-detect:    {'Yes' if config.get('auto_detect_game') else 'No'}"
                )
                print(
                    f"Start Maelstrom:{' Yes' if config.get('start_maelstrom', True) else ' No'}"
                )

                if session:
                    print("-" * 50)
                    print(f"Session Start:  {session.get('started_at', 'Unknown')}")
                    print(
                        f"Duration:       {session.get('duration_minutes', 0):.1f} min"
                    )
                    print(
                        f"Human Idle:     {session.get('human_idle_minutes', 0):.1f} min"
                    )
                    print(
                        f"Any Idle:       {session.get('automation_idle_minutes', 0):.1f} min"
                    )
                    print(f"Commands Exec:  {session.get('commands_executed', 0)}")
                    print(f"Trainer Cycles: {session.get('trainer_cycles', 0)}")
                    print(f"Game Events:    {session.get('game_events', 0)}")
                    print(
                        f"Trainers Used:  {', '.join(session.get('trainers_started', [])) or 'None'}"
                    )
                print("=" * 50 + "\n")

            elif subcmd == "configure":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py game configure <key> [value]")
                    print("\nConfigurable keys:")
                    print(
                        "  idle_timeout_minutes     - Minutes before auto-exit (0 = disabled)"
                    )
                    print("  idle_mode                - What counts as activity:")
                    print(
                        "                             human_only | automation_aware | never"
                    )
                    print("  auto_detect_game         - true/false")
                    print("  start_maelstrom          - true/false")
                    print("  enable_trainers          - true/false")
                    print(
                        "  count_trainer_cycles     - true/false (automation_aware mode)"
                    )
                    print(
                        "  count_maelstrom_commands - true/false (automation_aware mode)"
                    )
                    print(
                        "  count_game_events        - true/false (automation_aware mode)\n"
                    )
                    return

                key = sys.argv[3]
                value = sys.argv[4] if len(sys.argv) > 4 else None

                if value is None:
                    current = getattr(hub.game_mode.config, key, "Not found")
                    print(f"\n{key} = {current}\n")
                else:
                    # Parse value
                    if value.lower() in {"true", "yes", "1"}:
                        parsed = True
                    elif value.lower() in {"false", "no", "0"}:
                        parsed = False
                    else:
                        try:
                            parsed = int(value)
                        except ValueError:
                            parsed = value

                    hub.game_mode.configure(**{key: parsed})
                    print(f"\n✓ Set {key} = {parsed}\n")

            else:
                print(f"\n❌ Unknown game command: {subcmd}\n")

            return

        # Batch operations (50% cost savings)
        if cmd == "batch":
            if not hub.batch_manager:
                print("\n❌ Batch API not configured - set OPENAI_API_KEY in .env\n")
                return

            if len(sys.argv) < 3:
                print("\n🚀 Batch Operations (50% Cost Savings, ≤24h Completion)\n")
                print("Available commands:")
                print(
                    "  submit [max]   - Submit eligible tasks (default: 50, use aggressively!)"
                )
                print("  status         - List all active batches")
                print("  check <id>     - Check specific batch status")
                print("  task <id>      - Batch a single task\n")
                print(
                    "💡 Best Practice: Batch aggressively - all tasks complete within 24 hours\n"
                )
                print("Usage: python hub.py batch <command>\n")
                return

            subcmd = sys.argv[2].lower()

            if subcmd == "submit":
                max_tasks = int(sys.argv[3]) if len(sys.argv) > 3 else 50
                unbatched = hub.tasks.find_unbatched_tasks(max_count=max_tasks)

                if not unbatched:
                    print("\n[!] No eligible tasks for batching\n")
                    return

                print(f"\n[*] Found {len(unbatched)} unbatched tasks")
                batch_id = await hub.tasks.batch_multiple_tasks(max_tasks=max_tasks)

                if batch_id:
                    print(f"\n✅ Batch submitted: {batch_id}")
                    print(f"   Tasks: {len(unbatched)}")
                    print("   Cost savings: ~50%\n")
                else:
                    print("\n❌ Batch submission failed\n")

            elif subcmd == "status":
                active = hub.batch_manager.list_active_batches()
                if not active:
                    print("\n[!] No active batches\n")
                    return

                print(f"\nACTIVE BATCHES ({len(active)})")
                print("-" * 80)
                for b in active:
                    print(f"ID:     {b['id']}")
                    print(f"Status: {b['status']}")
                    if b.get("metadata"):
                        print(f"Meta:   {b['metadata']}")
                    print("-" * 80)
                print()

            elif subcmd == "check":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py batch check <batch_id>\n")
                    return

                batch_id = sys.argv[3]
                try:
                    status = hub.batch_manager.get_batch_status(batch_id)
                    print(f"\nBATCH STATUS: {batch_id}")
                    print("=" * 80)
                    print(f"Status:    {status['status']}")
                    print(f"Total:     {status['request_counts']['total']}")
                    print(f"Completed: {status['request_counts']['completed']}")
                    print(f"Failed:    {status['request_counts']['failed']}")
                    print("=" * 80 + "\n")
                except Exception as e:
                    print(f"\n❌ Error: {e}\n")

            elif subcmd == "task":
                if len(sys.argv) < 4:
                    print("\nUsage: python hub.py batch task <task_id>\n")
                    return
                task_id = sys.argv[3]
                batch_id = await hub.tasks.batch_task(task_id)
                if batch_id:
                    print(f"\n✓ Batch submitted: {batch_id}\n")
                else:
                    print(f"\n❌ Failed to batch task {task_id}\n")

            elif subcmd == "multiple":
                batch_id = await hub.tasks.batch_multiple_tasks()
                if batch_id:
                    print(f"\n✓ Batch submitted: {batch_id}\n")
                else:
                    print("\n❌ No tasks available to batch or batching failed\n")

            else:
                print(f"\n❌ Unknown batch command: {subcmd}\n")

            return

        # Legacy commands (maintained for backward compatibility)
        if cmd == "claim":
            actor = sys.argv[2] if len(sys.argv) > 2 else "Sixth"
            task = hub.tasks.claim_task(actor_name=actor)
            if task:
                print(f"\n--- TASK CLAIMED BY {actor.upper()} ---")
                print(f"ID: {task['id']}")
                print(f"Title: {_safe_text(task.get('title', ''))}")
                print(f"Artifacts: artifacts/guild/{task['id']}/")
                print("-----------------------------------\n")
            else:
                print("\nNo queued tasks found on the board.\n")
            return
        elif cmd == "complete":
            if len(sys.argv) < 3:
                print("\nUsage: python hub.py complete [TaskID]\n")
                return
            task_id = sys.argv[2]
            if hub.tasks.complete_task(task_id):
                print(f"\nTask {task_id} marked as Done.\n")
            else:
                print(f"\nTask {task_id} not found or already completed.\n")
            return
        elif cmd == "board":
            if not hub.tasks.guild:
                print("\n[ERROR] Guild board not available\n")
                return
            _, tasks, status_map = hub.tasks.guild.parse_board()

            # Filter for claimed but uncompleted tasks (In Progress)
            active_tasks = [t for t in tasks if t["status"] == "In Progress"]

            # Priority mapping for sorting
            priority_order = {"High": 0, "Medium": 1, "Low": 2}
            active_tasks.sort(key=lambda x: priority_order.get(x["priority"], 3))

            print("\n--- AAS ACTIVE TASK BOARD (In Progress) ---")

            if not active_tasks:
                print("\n[!] No tasks currently in progress.\n")
            else:
                current_priority = None
                for t in active_tasks:
                    if t["priority"] != current_priority:
                        current_priority = t["priority"]
                        print(f"\n[{current_priority.upper()} PRIORITY]")
                        print("-" * 80)
                        print(f"{'ID':<10} | {'Assignee':<12} | {'Title'}")
                        print("-" * 80)

                    assignee = t.get("assignee", "Unassigned")
                    safe_title = _safe_text(t.get("title", ""))
                    print(f"{t['id']:<10} | {assignee:<12} | {safe_title[:60]}")

            print("\n" + "=" * 80)
            # Show summary statistics
            done = sum(1 for t in tasks if t["status"] == "Done")
            in_progress = len(active_tasks)
            queued = sum(1 for t in tasks if t["status"] == "queued")
            blocked_tasks = hub.tasks.guild.get_blocked_tasks()
            blocked_count = len(blocked_tasks)

            print(
                f" Summary: {done} Done | {in_progress} In Progress | {queued} Queued | {blocked_count} Blocked"
            )

            if blocked_tasks:
                print(f"\n Blocked Tasks ({blocked_count}):")
                for bt in blocked_tasks[:5]:  # Show first 5
                    print(
                        f"   - {bt['id']} waiting on {', '.join(bt['blocking_tasks'])}"
                    )
                if len(blocked_tasks) > 5:
                    print(f"   ... and {len(blocked_tasks) - 5} more")

            print()
            return
        elif cmd == "blocked":
            if not hub.tasks.guild:
                print("\n[ERROR] Guild board not available\n")
                return
            blocked_tasks = hub.tasks.guild.get_blocked_tasks()

            if not blocked_tasks:
                print("\n[OK] No blocked tasks! All dependencies are satisfied.\n")
                return

            print(f"\n BLOCKED TASKS ({len(blocked_tasks)})")
            print("-" * 80)

            for bt in blocked_tasks:
                blocking = ", ".join(bt["blocking_tasks"])
                print(
                    f"\n{bt['id']} [{bt['priority'].upper()}]: "
                    f"{_safe_text(bt.get('title', ''))}"
                )
                print(f"   Waiting on: {blocking}")

            print("\n" + "-" * 80)
            print(f"Total: {len(blocked_tasks)} tasks blocked\n")
            return

    # 4. Start IPC, gRPC and Web Servers
    ipc_ports = resolved_ipc_ports
    ipc_task = asyncio.create_task(
        serve_ipc(port=config.ipc_port, service=hub.ipc, ports=ipc_ports)
    )

    grpc_port = int(os.getenv("AAS_GRPC_PORT", "50052"))
    grpc_server = serve_grpc(hub, port=grpc_port)

    # Start FastAPI in a separate thread or as a task
    app = create_app(hub)
    ssl_certfile = os.getenv("AAS_SSL_CERTFILE")
    ssl_keyfile = os.getenv("AAS_SSL_KEYFILE")
    ssl_kwargs = {}
    if ssl_certfile and ssl_keyfile:
        ssl_kwargs = {"ssl_certfile": ssl_certfile, "ssl_keyfile": ssl_keyfile}
    elif ssl_certfile or ssl_keyfile:
        logger.warning(
            "Both AAS_SSL_CERTFILE and AAS_SSL_KEYFILE are required for HTTPS. "
            "Continuing without TLS."
        )

    web_config = uvicorn.Config(
        app, host=web_host, port=web_port, log_level="info", **ssl_kwargs
    )
    web_server = uvicorn.Server(web_config)
    web_runtime = WebRuntime(
        host=web_host,
        port=web_port,
        ssl_kwargs=ssl_kwargs,
        server=web_server,
    )

    def _runtime_service_enabled(service_id: str, default: bool = True) -> bool:
        toggles = runtime_service_context.get("toggles")
        if toggles is None:
            return default
        try:
            return bool(toggles.is_enabled(service_id))
        except Exception:
            return default

    # 5. Start background batch monitor (always running, checks config dynamically)
    batch_monitor_task = None
    if hub.batch_manager:

        async def run_batch_monitor():
            """Background task to monitor and auto-submit batch jobs (checks config on each iteration)."""
            logger.info(
                "Starting background batch monitor (config-driven intervals, toggle-enabled)"
            )
            error_backoff = 60
            while True:
                try:
                    # Check if auto-monitor is enabled (allows runtime toggling)
                    if not _runtime_service_enabled("batch_auto_monitor", True):
                        await asyncio.sleep(10)
                        continue
                    if not hub.config.batch_auto_monitor:
                        await asyncio.sleep(10)
                        continue

                    interval = max(
                        5, int(getattr(hub.config, "batch_monitor_scan_interval", 60))
                    )
                    active_batches = []
                    with contextlib.suppress(Exception):
                        # Avoid blocking the event loop on network-bound batch API calls.
                        active_batches = await asyncio.to_thread(
                            hub.batch_manager.list_active_batches
                        )

                    # When batches exist, use the tighter check interval if configured
                    if active_batches:
                        interval = min(
                            interval,
                            max(
                                5,
                                int(
                                    getattr(
                                        hub.config,
                                        "batch_monitor_check_interval",
                                        interval,
                                    )
                                ),
                            ),
                        )

                    # Find eligible unbatched tasks (scan up to 50)
                    max_tasks = max(
                        1, int(getattr(hub.config, "batch_monitor_max_tasks", 50))
                    )
                    min_tasks = max(
                        1, int(getattr(hub.config, "batch_monitor_min_tasks", 3))
                    )
                    # parse_board does file I/O; keep it off the event loop.
                    unbatched = await asyncio.to_thread(
                        hub.tasks.find_unbatched_tasks, max_tasks
                    )

                    if len(unbatched) >= min_tasks:  # Batch when threshold is met
                        logger.info(
                            f"Found {len(unbatched)} unbatched tasks - auto-submitting (≤24h completion)"
                        )
                        batch_id = await hub.tasks.batch_multiple_tasks(
                            max_tasks=max_tasks
                        )
                        if batch_id:
                            logger.success(
                                f"Auto-submitted batch: {batch_id} ({len(unbatched)} tasks)"
                            )
                        error_backoff = 60  # reset after success

                    await asyncio.sleep(interval)
                except Exception as e:
                    logger.error(f"Batch monitor error: {e}")
                    # Back off to avoid log spam when API rejects (e.g., archived project / 401)
                    await asyncio.sleep(error_backoff)
                    error_backoff = min(error_backoff * 2, 600)

        batch_monitor_task = asyncio.create_task(run_batch_monitor())

    # 5b. Start background batch polling for pipeline runs
    batch_polling_task = None
    if hub.batch_manager:
        try:
            from core.automation.batch_polling_service import BatchPollingService

            batch_poller = BatchPollingService(hub)
            setattr(hub, "_batch_poller", batch_poller)
            batch_polling_task = asyncio.create_task(batch_poller.run())
        except Exception as exc:
            logger.warning(f"Failed to start batch polling service: {exc}")

    # 6. Health cache refresher
    async def run_health_cache():
        interval = int(os.getenv("AAS_HEALTH_CACHE_INTERVAL", "10"))
        interval = max(5, interval)
        while True:
            try:
                await asyncio.to_thread(hub.refresh_health_cache)
            except Exception as e:
                logger.debug(f"Health cache error: {e}")
            await asyncio.sleep(interval)

    health_cache_task = asyncio.create_task(run_health_cache())

    # 7. Health/agent broadcaster for WebSocket clients (push vs. polling)
    async def run_ws_broadcaster():
        last_health_hash = None
        last_agents_hash = None
        while True:
            try:
                await asyncio.sleep(15)
                if not _runtime_service_enabled("ws_broadcaster", True):
                    continue
                if not hub.ws:
                    continue
                # Offload sync health/agent aggregation to keep the loop responsive.
                health = await asyncio.to_thread(hub.get_health_summary_cached)
                agents = await asyncio.to_thread(hub.collaboration.get_active_agents)
                # Hash payloads to avoid spam
                h_bytes = json.dumps(health, sort_keys=True).encode()
                a_bytes = json.dumps(agents, sort_keys=True).encode()
                health_hash = hashlib.sha256(h_bytes).hexdigest()
                agents_hash = hashlib.sha256(a_bytes).hexdigest()
                if health_hash != last_health_hash:
                    last_health_hash = health_hash
                    await hub.ws.broadcast(
                        {"event_type": "HEALTH_UPDATE", "payload": health}
                    )
                if agents_hash != last_agents_hash:
                    last_agents_hash = agents_hash
                    await hub.ws.broadcast(
                        {"event_type": "AGENT_UPDATE", "payload": agents}
                    )
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.debug(f"WS broadcaster error: {e}")
        logger.info("WS broadcaster stopped")

    ws_broadcast_task = asyncio.create_task(run_ws_broadcaster())

    # 8. GitHub poller + OpenAI reconcile (if configured)
    async def run_github_loop():
        if not getattr(hub, "github", None):
            return
        poll_interval = int(os.getenv("GITHUB_POLL_INTERVAL_SECONDS", "300"))
        owner = os.getenv("GITHUB_OWNER")
        repo = os.getenv("GITHUB_REPO")
        token = os.getenv("GITHUB_TOKEN")
        branch = os.getenv("GITHUB_BRANCH", "main")
        api_key = os.getenv("OPENAI_API_KEY")
        model = os.getenv("OPENAI_MODEL", "gpt-4.1")
        while True:
            try:
                if not _runtime_service_enabled("github_loop", True):
                    await asyncio.sleep(min(60, poll_interval))
                    continue
                # Poll GitHub if enabled
                if (
                    owner
                    and repo
                    and _is_automation_enabled(hub.github, "github.poller")
                ):
                    await hub.github.poll_and_enqueue(owner, repo, token, branch)
                # Submit queued jobs to OpenAI if automation enabled
                if api_key and _is_automation_enabled(hub.github, "openai.analysis"):
                    await hub.github.submit_openai_jobs(api_key=api_key, model=model)
                    await hub.github.reconcile_openai(api_key=api_key)
            except Exception as e:
                logger.debug(f"GitHub loop error: {e}")
            await asyncio.sleep(min(60, poll_interval))

    def _is_automation_enabled(github_integration, automation_id: str) -> bool:
        try:
            with github_integration._connect() as conn:
                row = conn.execute(
                    "SELECT enabled FROM automations WHERE id=?", (automation_id,)
                ).fetchone()
                return bool(row and row[0])
        except Exception:
            return False

    github_task = asyncio.create_task(run_github_loop())

    # 9. Game Mode idle timeout monitor
    async def run_game_mode_monitor():
        """Background task to check game mode idle timeout."""
        logger.debug("Game Mode monitor started")
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                if hub.game_mode._state.name == "ACTIVE":
                    await hub.game_mode._check_idle_timeout()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.debug(f"Game mode monitor error: {e}")
        logger.debug("Game Mode monitor stopped")

    game_mode_task = asyncio.create_task(run_game_mode_monitor())

    # 10. Autonomous Workspace Maintenance (Daily)
    async def run_maintenance_loop():
        while True:
            try:
                if not _runtime_service_enabled("maintenance_loop", True):
                    await asyncio.sleep(60)
                    continue
                logger.info("Triggering autonomous workspace maintenance...")
                # Run maintenance off the event loop so startup stays responsive.
                await asyncio.to_thread(hub.workspace.auto_maintain_workspace)
            except Exception as e:
                logger.error(f"Maintenance loop error: {e}")
            await asyncio.sleep(86400)  # 24 hours

    maintenance_task = asyncio.create_task(run_maintenance_loop())

    # 11. Meta-Learning Orchestration Runtime
    async def run_meta_learning_orchestration():
        """
        Activate meta-learning orchestration systems for exponential capability growth.
        
        Now uses UnifiedIntelligence for insight aggregation and learning.
        """
        logger.info("Activating meta-learning orchestration runtime...")
        interval = int(os.getenv("AAS_META_LEARNING_INTERVAL", "300"))  # 5 min default
        interval = max(60, interval)
        
        evolution_interval = 86400  # 24 hours for evolution cycles
        last_evolution = 0.0
        
        while True:
            try:
                # 1. Unified Intelligence - aggregate insights from all sources
                try:
                    intel = hub.unified_intelligence
                    # Aggregate insights periodically
                    aggregated = await intel.aggregate_insights()
                    if aggregated:
                        logger.info(
                            f"📊 Aggregated {len(aggregated)} collective insights"
                        )
                except Exception as e:
                    logger.debug(f"Unified intelligence aggregation: {e}")
                
                # 2. Plugin Communication Hub - coordinate multi-plugin tasks
                try:
                    comm_hub = hub.plugin_communication_hub
                    # Process pending inter-plugin messages
                    if hasattr(comm_hub, 'process_pending_messages'):
                        await comm_hub.process_pending_messages()
                except Exception as e:
                    logger.debug(f"Plugin communication hub processing: {e}")
                
                # 3. Evolution Controller - periodic self-improvement cycles
                now = asyncio.get_event_loop().time()
                if now - last_evolution >= evolution_interval:
                    try:
                        evo = hub.evolution_controller
                        if hasattr(evo, 'run_evolution_cycle'):
                            logger.info("Running meta-learning evolution cycle...")
                            await evo.run_evolution_cycle()
                            last_evolution = now
                    except Exception as e:
                        logger.warning(f"Evolution cycle: {e}")
                
                # 4. Plugin Discovery Engine - scan for new capabilities (weekly)
                if int(now / 604800) > int(last_evolution / 604800):  # Weekly scan
                    try:
                        discovery = hub.plugin_communication_hub
                        if hasattr(discovery, 'discover_external_plugins'):
                            logger.info("Running plugin discovery scan...")
                            await discovery.discover_external_plugins()
                    except Exception as e:
                        logger.debug(f"Plugin discovery: {e}")
                
            except Exception as e:
                logger.error(f"Meta-learning orchestration error: {e}")
            
            await asyncio.sleep(interval)
    
    meta_learning_task = asyncio.create_task(run_meta_learning_orchestration())

    gateway_tasks: dict[str, asyncio.Task] = {}
    if getattr(hub, "agent_gateway", None):
        gateway = hub.agent_gateway
        if gateway is not None:
            gateway_tasks = await gateway.start()

    logger.success(
        f"AAS Hub is now running (IPC candidates: {ipc_ports}, Web: {web_host}:{web_port})"
    )
    if batch_monitor_task:
        status = "ENABLED" if config.batch_auto_monitor else "DISABLED"
        logger.info(
            f"Batch auto-monitor: {status} (aggressive batching, ≤24h completion, runtime toggle)"
        )

    web_task = asyncio.create_task(web_runtime.server.serve())
    web_runtime.task = web_task
    background_tasks = [
        ipc_task,
        web_task,
        health_cache_task,
        ws_broadcast_task,
        github_task,
        game_mode_task,
        maintenance_task,
        meta_learning_task,
    ]
    smart_api_task = asyncio.create_task(
        run_api_self_repair(
            app=app,
            web_runtime=web_runtime,
            background_tasks=background_tasks,
            update_runtime=_update_web_runtime,
        )
    )
    background_tasks.append(smart_api_task)
    if hive_core_task:
        background_tasks.append(hive_core_task)
    if module_tasks:
        background_tasks.extend(module_tasks)
    if batch_monitor_task:
        background_tasks.append(batch_monitor_task)
    if gateway_tasks:
        background_tasks.extend(gateway_tasks.values())
    if hive_nats_bridge_task:
        background_tasks.append(hive_nats_bridge_task)
    if events_nats_bridge_task:
        background_tasks.append(events_nats_bridge_task)

    def _track_task(task: asyncio.Task, name: str) -> None:
        def _done_callback(done_task: asyncio.Task) -> None:
            if done_task.cancelled():
                return
            try:
                exc = done_task.exception()
            except Exception as e:
                logger.error(f"{name} task inspection failed: {e}")
                return
            if exc:
                logger.error(f"{name} task failed: {exc}")
            else:
                logger.info(f"{name} task stopped")

        task.add_done_callback(_done_callback)

    _track_task(ipc_task, "IPC")
    _track_task(web_task, "Web server")
    _track_task(health_cache_task, "Health cache")
    _track_task(ws_broadcast_task, "WS broadcaster")
    _track_task(github_task, "GitHub loop")
    _track_task(game_mode_task, "Game mode monitor")
    _track_task(maintenance_task, "Maintenance loop")
    _track_task(meta_learning_task, "Meta-learning orchestration")
    _track_task(smart_api_task, "API self-repair")
    if hive_core_task:
        _track_task(hive_core_task, "Hive core init")
    for index, task in enumerate(module_tasks, start=1):
        _track_task(task, f"Module hive {index}")
    if batch_monitor_task:
        _track_task(batch_monitor_task, "Batch monitor")
    for name, task in gateway_tasks.items():
        _track_task(task, f"Agent gateway {name}")

    async def _graceful_shutdown() -> None:
        logger.info("AAS Hub shutting down gracefully...")
        if web_runtime.server:
            web_runtime.server.should_exit = True
        for server in web_runtime.alias_servers.values():
            server.should_exit = True
        with contextlib.suppress(Exception):
            await hub.shutdown()
        with contextlib.suppress(Exception):
            await hub.module_registry.stop_all()
        current_web_task = web_runtime.task
        tasks_to_cancel = [
            task for task in background_tasks if task is not current_web_task
        ]
        for task in tasks_to_cancel:
            task.cancel()
        await asyncio.gather(*tasks_to_cancel, return_exceptions=True)
        if current_web_task and not current_web_task.done():
            try:
                await asyncio.wait_for(current_web_task, timeout=10)
            except asyncio.TimeoutError:
                current_web_task.cancel()
                with contextlib.suppress(Exception):
                    await current_web_task

    shutdown_state["allow_graceful"] = True
    try:
        await shutdown_event.wait()
        await _graceful_shutdown()
    finally:
        if "pid_file" in locals():
            try:
                current_pid = str(os.getpid())
                if (
                    pid_file.exists()
                    and pid_file.read_text(encoding="utf-8").strip() == current_pid
                ):
                    pid_file.unlink()
                    logger.debug("Removed PID file on shutdown")
            except Exception as e:
                logger.warning(f"Failed to clean up PID file: {e}")


if __name__ == "__main__":
    asyncio.run(main())
