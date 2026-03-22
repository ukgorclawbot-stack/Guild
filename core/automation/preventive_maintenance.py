from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import threading
import time
import contextlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger


def _truthy(value: Optional[str], default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _safe_int(value: Optional[str], default: int, minimum: int = 0) -> int:
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError:
        return default
    return max(minimum, parsed)


def _tail(text: str, max_lines: int = 20) -> str:
    lines = (text or "").splitlines()
    if len(lines) <= max_lines:
        return "\n".join(lines)
    return "\n".join(lines[-max_lines:])


class PreventiveMaintenanceService:
    """Runs low-risk preventative maintenance while the hub is idle."""

    def __init__(self, hub: Any, workspace_root: Path | str = ".") -> None:
        self.hub = hub
        self.workspace_root = Path(workspace_root)
        self.report_dir = self.workspace_root / "artifacts" / "preventive_maintenance"
        self.latest_report_path = self.report_dir / "latest.json"
        self.history_path = self.report_dir / "history.jsonl"
        self._last_run_by_step: Dict[str, float] = {}
        self._cycle_lock = threading.Lock()

    def enabled(self) -> bool:
        return _truthy(os.getenv("AAS_PREVENTIVE_MAINTENANCE_ENABLED"), True)

    def loop_interval_seconds(self) -> int:
        return _safe_int(os.getenv("AAS_PREVENTIVE_LOOP_INTERVAL_SECONDS"), 900, 30)

    def initial_delay_seconds(self) -> int:
        return _safe_int(os.getenv("AAS_PREVENTIVE_INITIAL_DELAY_SECONDS"), 45, 0)

    def strict_dependabot_first(self) -> bool:
        return _truthy(os.getenv("AAS_PREVENTIVE_STRICT_DEPENDABOT_FIRST"), True)

    def read_latest_report(self) -> Dict[str, Any]:
        try:
            if not self.latest_report_path.exists():
                return {}
            payload = json.loads(self.latest_report_path.read_text(encoding="utf-8"))
            return payload if isinstance(payload, dict) else {}
        except Exception:
            return {}

    def run_cycle(self, trigger: str = "scheduled") -> Dict[str, Any]:
        if not self.enabled():
            report = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "trigger": trigger,
                "overall_status": "disabled",
                "steps": [],
                "top_priority": None,
            }
            self._persist_report(report)
            return report

        if not self._cycle_lock.acquire(blocking=False):
            return {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "trigger": trigger,
                "overall_status": "skipped",
                "reason": "cycle_in_progress",
                "steps": [],
                "top_priority": None,
            }

        try:
            steps = []
            dependabot_step = self._run_dependabot_step()
            steps.append(dependabot_step)

            strict = self.strict_dependabot_first()
            critical_high_open = int(dependabot_step.get("critical_high_open", 0) or 0)
            security_blocked = strict and critical_high_open > 0

            if security_blocked:
                steps.append(
                    self._blocked_step(
                        "code_reviews",
                        "Code review triage blocked by open critical/high Dependabot alerts",
                    )
                )
            else:
                steps.append(self._run_code_review_step())

            steps.append(self._run_merlin_seed_step())

            if security_blocked:
                steps.append(
                    self._blocked_step(
                        "self_tests",
                        "Self tests blocked by open critical/high Dependabot alerts",
                    )
                )
                steps.append(
                    self._blocked_step(
                        "research",
                        "Research blocked by open critical/high Dependabot alerts",
                    )
                )
                steps.append(
                    self._blocked_step(
                        "workspace_hygiene",
                        "Workspace hygiene blocked by open critical/high Dependabot alerts",
                    )
                )
            else:
                steps.append(self._run_self_test_step())
                steps.append(self._run_research_step())
                steps.append(self._run_workspace_hygiene_step())

            overall_status = self._aggregate_status(steps)
            top_priority = self._pick_top_priority(steps)

            report = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "trigger": trigger,
                "overall_status": overall_status,
                "steps": steps,
                "top_priority": top_priority,
                "policy": {
                    "strict_dependabot_first": strict,
                    "security_blocked": security_blocked,
                },
            }
            self._persist_report(report)
            return report
        finally:
            self._cycle_lock.release()

    def _blocked_step(self, name: str, summary: str) -> Dict[str, Any]:
        return {
            "name": name,
            "status": "skipped",
            "summary": summary,
            "priority_score": 0,
            "blocked_by": "dependabot",
        }

    def _aggregate_status(self, steps: list[Dict[str, Any]]) -> str:
        statuses = {step.get("status") for step in steps}
        if "error" in statuses:
            return "error"
        if "attention" in statuses:
            return "attention"
        if statuses == {"skipped"}:
            return "skipped"
        return "ok"

    def _pick_top_priority(
        self, steps: list[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        actionable = [
            step
            for step in steps
            if step.get("status") in {"attention", "error"}
            and int(step.get("priority_score", 0)) > 0
        ]
        if not actionable:
            return None
        top = sorted(
            actionable,
            key=lambda item: int(item.get("priority_score", 0)),
            reverse=True,
        )[0]
        return {
            "name": top.get("name"),
            "status": top.get("status"),
            "priority_score": int(top.get("priority_score", 0)),
            "summary": top.get("summary"),
        }

    def _persist_report(self, report: Dict[str, Any]) -> None:
        try:
            self.report_dir.mkdir(parents=True, exist_ok=True)
            self.latest_report_path.write_text(
                json.dumps(report, indent=2), encoding="utf-8"
            )
            with self.history_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(report) + "\n")
        except Exception as exc:
            logger.warning(f"Failed to persist preventive maintenance report: {exc}")

    def _step_due(self, step_name: str, interval_seconds: int) -> bool:
        now = time.time()
        last_run = self._last_run_by_step.get(step_name)
        if last_run is None:
            self._last_run_by_step[step_name] = now
            return True
        if now - last_run >= interval_seconds:
            self._last_run_by_step[step_name] = now
            return True
        return False

    def _run_command(
        self, command: list[str], timeout_seconds: int = 60
    ) -> Dict[str, Any]:
        try:
            result = subprocess.run(
                command,
                cwd=str(self.workspace_root),
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
            return {
                "ok": result.returncode == 0,
                "return_code": result.returncode,
                "stdout": result.stdout or "",
                "stderr": result.stderr or "",
            }
        except FileNotFoundError as exc:
            return {"ok": False, "return_code": -1, "stdout": "", "stderr": str(exc)}
        except Exception as exc:
            return {"ok": False, "return_code": -1, "stdout": "", "stderr": str(exc)}

    def _launch_detached_command(self, command: str) -> Dict[str, Any]:
        creation_flags = 0
        popen_kwargs: Dict[str, Any] = {
            "cwd": str(self.workspace_root),
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "stdin": subprocess.DEVNULL,
            "shell": True,
        }
        if os.name == "nt":
            creation_flags |= getattr(subprocess, "DETACHED_PROCESS", 0)
            creation_flags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            creation_flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
            popen_kwargs["creationflags"] = creation_flags
        else:
            popen_kwargs["start_new_session"] = True

        try:
            proc = subprocess.Popen(command, **popen_kwargs)
            return {"ok": True, "pid": proc.pid, "command": command}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "command": command}

    def _resolve_repo(self) -> tuple[Optional[str], Optional[str]]:
        owner = (os.getenv("GITHUB_OWNER") or "").strip() or None
        repo = (os.getenv("GITHUB_REPO") or "").strip() or None
        if owner and repo:
            return owner, repo

        remote_result = self._run_command(
            ["git", "config", "--get", "remote.origin.url"], timeout_seconds=5
        )
        if not remote_result.get("ok"):
            return None, None

        remote = (remote_result.get("stdout") or "").strip()
        if remote.startswith("git@github.com:"):
            slug = remote.split(":", 1)[1]
        elif "github.com/" in remote:
            slug = remote.split("github.com/", 1)[1]
        else:
            return None, None

        slug = slug[:-4] if slug.endswith(".git") else slug
        parts = [part for part in slug.split("/") if part]
        if len(parts) < 2:
            return None, None
        return parts[0], parts[1]

    def _run_dependabot_step(self) -> Dict[str, Any]:
        enabled = _truthy(os.getenv("AAS_PREVENTIVE_DEPENDABOT_ENABLED"), True)
        if not enabled:
            return {
                "name": "dependabot",
                "status": "skipped",
                "summary": "Dependabot triage disabled",
                "priority_score": 0,
            }

        interval = _safe_int(
            os.getenv("AAS_PREVENTIVE_DEPENDABOT_INTERVAL_SECONDS"), 900, 60
        )
        if not self._step_due("dependabot", interval):
            return {
                "name": "dependabot",
                "status": "skipped",
                "summary": "Dependabot triage skipped due to cadence",
                "priority_score": 0,
            }

        owner, repo = self._resolve_repo()
        if not owner or not repo:
            return {
                "name": "dependabot",
                "status": "skipped",
                "summary": "GitHub owner/repo not configured",
                "priority_score": 0,
            }

        cmd = [
            "gh",
            "api",
            f"repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100",
        ]
        result = self._run_command(cmd, timeout_seconds=30)
        if not result.get("ok"):
            return {
                "name": "dependabot",
                "status": "skipped",
                "summary": "Dependabot query unavailable",
                "priority_score": 0,
                "error": _tail(result.get("stderr", ""), 6),
            }

        try:
            alerts = json.loads(result.get("stdout") or "[]")
            if not isinstance(alerts, list):
                alerts = []
        except json.JSONDecodeError as exc:
            return {
                "name": "dependabot",
                "status": "error",
                "summary": "Dependabot response was not valid JSON",
                "priority_score": 80,
                "error": str(exc),
            }

        severity_rank = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        severity_counts: Dict[str, int] = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
        }
        top_alerts = []
        for alert in alerts:
            advisory = alert.get("security_advisory") or {}
            dependency = alert.get("dependency") or {}
            package = (dependency.get("package") or {}).get("name")
            severity = str(advisory.get("severity") or "unknown").lower()
            manifest_path = alert.get("manifest_path")
            if severity in severity_counts:
                severity_counts[severity] += 1
            top_alerts.append(
                {
                    "severity": severity,
                    "package": package,
                    "manifest_path": manifest_path,
                }
            )

        top_alerts = sorted(
            top_alerts,
            key=lambda item: severity_rank.get(str(item.get("severity")), 0),
            reverse=True,
        )[:15]
        critical_high_open = severity_counts["critical"] + severity_counts["high"]

        if severity_counts["critical"] > 0:
            score = 100
            status = "attention"
        elif severity_counts["high"] > 0:
            score = 90
            status = "attention"
        elif sum(severity_counts.values()) > 0:
            score = 60
            status = "attention"
        else:
            score = 0
            status = "ok"

        return {
            "name": "dependabot",
            "status": status,
            "summary": f"{sum(severity_counts.values())} open alerts ({critical_high_open} critical/high)",
            "priority_score": score,
            "owner": owner,
            "repo": repo,
            "open_alerts": sum(severity_counts.values()),
            "critical_high_open": critical_high_open,
            "severity_counts": severity_counts,
            "top_alerts": top_alerts,
        }

    def _run_code_review_step(self) -> Dict[str, Any]:
        enabled = _truthy(os.getenv("AAS_PREVENTIVE_CODE_REVIEW_ENABLED"), True)
        if not enabled:
            return {
                "name": "code_reviews",
                "status": "skipped",
                "summary": "Code review triage disabled",
                "priority_score": 0,
            }

        interval = _safe_int(
            os.getenv("AAS_PREVENTIVE_CODE_REVIEW_INTERVAL_SECONDS"), 1200, 60
        )
        if not self._step_due("code_reviews", interval):
            return {
                "name": "code_reviews",
                "status": "skipped",
                "summary": "Code review triage skipped due to cadence",
                "priority_score": 0,
            }

        cmd = [
            "gh",
            "pr",
            "list",
            "--state",
            "open",
            "--limit",
            "50",
            "--json",
            "number,title,isDraft,reviewDecision,url",
        ]
        result = self._run_command(cmd, timeout_seconds=30)
        if not result.get("ok"):
            return {
                "name": "code_reviews",
                "status": "skipped",
                "summary": "Pull request triage unavailable",
                "priority_score": 0,
                "error": _tail(result.get("stderr", ""), 6),
            }

        try:
            prs = json.loads(result.get("stdout") or "[]")
            if not isinstance(prs, list):
                prs = []
        except json.JSONDecodeError as exc:
            return {
                "name": "code_reviews",
                "status": "error",
                "summary": "PR list response was not valid JSON",
                "priority_score": 40,
                "error": str(exc),
            }

        actionable = [
            pr
            for pr in prs
            if not bool(pr.get("isDraft"))
            and str(pr.get("reviewDecision") or "").upper() != "APPROVED"
        ]
        status = "attention" if actionable else "ok"
        score = 40 if actionable else 0

        return {
            "name": "code_reviews",
            "status": status,
            "summary": f"{len(actionable)} PRs need review attention",
            "priority_score": score,
            "open_prs": len(prs),
            "actionable_prs": len(actionable),
            "sample": actionable[:10],
        }

    def _run_merlin_seed_step(self) -> Dict[str, Any]:
        enabled = _truthy(os.getenv("AAS_PREVENTIVE_MERLIN_SEED_ENABLED"), True)
        if not enabled:
            return {
                "name": "merlin_seed",
                "status": "skipped",
                "summary": "Merlin seed checks disabled",
                "priority_score": 0,
            }

        interval = _safe_int(
            os.getenv("AAS_PREVENTIVE_MERLIN_INTERVAL_SECONDS"), 600, 30
        )
        if not self._step_due("merlin_seed", interval):
            return {
                "name": "merlin_seed",
                "status": "skipped",
                "summary": "Merlin seed checks skipped due to cadence",
                "priority_score": 0,
            }

        required = _truthy(os.getenv("AAS_MERLIN_SEED_REQUIRED"), False)
        stale_after = _safe_int(os.getenv("AAS_MERLIN_SEED_STALE_SECONDS"), 7200, 60)
        status_path = Path(
            os.getenv(
                "AAS_MERLIN_SEED_STATUS_FILE", "artifacts/merlin_seed_status.json"
            )
        )
        if not status_path.is_absolute():
            status_path = self.workspace_root / status_path

        manager_status: Dict[str, Any] = {}
        with contextlib.suppress(Exception):
            manager_status = self.hub.merlin.status()

        seed_status = {}
        if status_path.exists():
            try:
                raw = json.loads(status_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    seed_status = raw
            except Exception:
                seed_status = {}

        if not seed_status and not required:
            return {
                "name": "merlin_seed",
                "status": "ok",
                "summary": "Merlin seed not configured (optional)",
                "priority_score": 0,
                "manager_status": manager_status,
            }

        updated_at = self._parse_timestamp(seed_status.get("updated_at"))
        stale = False
        if updated_at is not None:
            stale = (time.time() - updated_at) > stale_after

        seed_state = str(seed_status.get("status") or "unknown").lower()
        manager_running = bool(manager_status.get("running"))

        orchestrated = None
        auto_orchestrate = _truthy(os.getenv("AAS_MERLIN_SEED_AUTO_ORCHESTRATE"), True)
        start_command = (os.getenv("AAS_MERLIN_SEED_START_COMMAND") or "").strip()
        idle = self._is_idle()

        needs_start = (
            not manager_running
            and (seed_state in {"failed", "stopped", "unknown"} or stale)
            and auto_orchestrate
            and idle
        )
        if needs_start and start_command:
            orchestrated = self._launch_detached_command(start_command)

        if seed_state == "complete":
            status = "ok"
            score = 0
            summary = "Merlin seed target complete"
        elif manager_running and not stale:
            status = "ok"
            score = 0
            summary = "Merlin seed active"
        elif orchestrated and orchestrated.get("ok"):
            status = "ok"
            score = 0
            summary = "Merlin seed restart command launched"
        else:
            status = "attention"
            score = 35
            summary = "Merlin seed requires attention"

        return {
            "name": "merlin_seed",
            "status": status,
            "summary": summary,
            "priority_score": score,
            "required": required,
            "stale": stale,
            "seed_status": seed_status,
            "manager_status": manager_status,
            "idle": idle,
            "orchestrated": orchestrated,
        }

    def _run_self_test_step(self) -> Dict[str, Any]:
        enabled = _truthy(os.getenv("AAS_PREVENTIVE_SELF_TEST_ENABLED"), True)
        if not enabled:
            return {
                "name": "self_tests",
                "status": "skipped",
                "summary": "Self tests disabled",
                "priority_score": 0,
            }

        interval = _safe_int(
            os.getenv("AAS_PREVENTIVE_SELF_TEST_INTERVAL_SECONDS"), 7200, 60
        )
        if not self._step_due("self_tests", interval):
            return {
                "name": "self_tests",
                "status": "skipped",
                "summary": "Self tests skipped due to cadence",
                "priority_score": 0,
            }

        timeout_seconds = _safe_int(
            os.getenv("AAS_PREVENTIVE_SELF_TEST_TIMEOUT_SECONDS"), 900, 10
        )
        command_text = (os.getenv("AAS_PREVENTIVE_SELF_TEST_COMMAND") or "").strip()
        if command_text:
            parts = shlex.split(command_text, posix=(os.name != "nt"))
        else:
            validator = self.workspace_root / "scripts" / "validate_contracts.py"
            if validator.exists():
                parts = [
                    os.getenv("PYTHON_EXECUTABLE")
                    or os.getenv("PYTHON")
                    or sys.executable,
                    "scripts/validate_contracts.py",
                    "--include-examples",
                ]
            else:
                return {
                    "name": "self_tests",
                    "status": "skipped",
                    "summary": "No self-test command configured",
                    "priority_score": 0,
                }

        result = self._run_command(parts, timeout_seconds=timeout_seconds)
        if result.get("ok"):
            return {
                "name": "self_tests",
                "status": "ok",
                "summary": "Self tests passed",
                "priority_score": 0,
                "command": parts,
                "output": _tail(result.get("stdout", ""), 8),
            }

        return {
            "name": "self_tests",
            "status": "attention",
            "summary": "Self tests failed",
            "priority_score": 45,
            "command": parts,
            "return_code": result.get("return_code"),
            "error": _tail(result.get("stderr", ""), 10),
            "output": _tail(result.get("stdout", ""), 10),
        }

    def _run_research_step(self) -> Dict[str, Any]:
        enabled = _truthy(os.getenv("AAS_PREVENTIVE_RESEARCH_ENABLED"), True)
        if not enabled:
            return {
                "name": "research",
                "status": "skipped",
                "summary": "Research recommendations disabled",
                "priority_score": 0,
            }

        interval = _safe_int(
            os.getenv("AAS_PREVENTIVE_RESEARCH_INTERVAL_SECONDS"), 10800, 60
        )
        if not self._step_due("research", interval):
            return {
                "name": "research",
                "status": "skipped",
                "summary": "Research recommendations skipped due to cadence",
                "priority_score": 0,
            }

        try:
            recommendations = (
                self.hub.contextual_intelligence.get_smart_recommendations(
                    context="security"
                )
            )
            return {
                "name": "research",
                "status": "ok",
                "summary": f"Generated {len(recommendations)} smart recommendations",
                "priority_score": 0,
                "recommendations": recommendations[:8],
            }
        except Exception as exc:
            return {
                "name": "research",
                "status": "skipped",
                "summary": "Research recommendations unavailable",
                "priority_score": 0,
                "error": str(exc),
            }

    def _run_workspace_hygiene_step(self) -> Dict[str, Any]:
        enabled = _truthy(os.getenv("AAS_PREVENTIVE_WORKSPACE_HYGIENE_ENABLED"), True)
        if not enabled:
            return {
                "name": "workspace_hygiene",
                "status": "skipped",
                "summary": "Workspace hygiene disabled",
                "priority_score": 0,
            }

        interval = _safe_int(
            os.getenv("AAS_PREVENTIVE_WORKSPACE_HYGIENE_INTERVAL_SECONDS"), 43200, 300
        )
        if not self._step_due("workspace_hygiene", interval):
            return {
                "name": "workspace_hygiene",
                "status": "skipped",
                "summary": "Workspace hygiene skipped due to cadence",
                "priority_score": 0,
            }

        try:
            self.hub.workspace.auto_maintain_workspace()
            return {
                "name": "workspace_hygiene",
                "status": "ok",
                "summary": "Workspace hygiene completed",
                "priority_score": 0,
            }
        except Exception as exc:
            return {
                "name": "workspace_hygiene",
                "status": "error",
                "summary": "Workspace hygiene failed",
                "priority_score": 20,
                "error": str(exc),
            }

    def _is_idle(self) -> bool:
        try:
            guild = getattr(self.hub.tasks, "guild", None)
            if guild is None:
                return True
            _, tasks, _ = guild.parse_board()
            for task in tasks:
                state = str(task.get("status") or "").strip().lower()
                if state in {"in progress", "running", "active"}:
                    return False
        except Exception:
            return True
        return True

    def _parse_timestamp(self, value: Any) -> Optional[float]:
        if not value:
            return None
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            return datetime.fromisoformat(text).timestamp()
        except ValueError:
            return None
