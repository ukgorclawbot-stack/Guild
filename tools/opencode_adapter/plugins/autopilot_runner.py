"""OpenCode Adapter plugin: run repo-local autopilot loop.

This is intentionally a thin wrapper around `tools/opencode_autopilot/autopilot.py`.
It exists so contract-driven flows can invoke long-running batches via an explicit
agent chain step (e.g. `--agent-chain autopilot`).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


def _repo_root() -> Path:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"], text=True
        ).strip()
        if out:
            return Path(out)
    except Exception:
        pass
    return Path.cwd()


def _resolve_python(contract: Dict[str, Any]) -> str:
    cfg = contract.get("autopilot")
    if isinstance(cfg, dict) and cfg.get("python"):
        return str(cfg.get("python"))
    return sys.executable


def _resolve_state(contract: Dict[str, Any]) -> str:
    cfg = contract.get("autopilot")
    if isinstance(cfg, dict) and cfg.get("state"):
        return str(cfg.get("state"))
    return ".opencode/states/refactor_web_server.state.json"


def _resolve_time_budget(contract: Dict[str, Any]) -> int:
    cfg = contract.get("autopilot")
    if isinstance(cfg, dict) and cfg.get("time_budget_min") is not None:
        try:
            raw = cfg.get("time_budget_min")
            return int(str(raw))
        except Exception:
            return 60
    return 60


def _resolve_iterations(contract: Dict[str, Any]) -> Optional[int]:
    cfg = contract.get("autopilot")
    if isinstance(cfg, dict) and cfg.get("iterations") is not None:
        try:
            raw = cfg.get("iterations")
            return int(str(raw))
        except Exception:
            return None
    return None


def _build_env(contract: Dict[str, Any]) -> Dict[str, str]:
    env = os.environ.copy()
    cfg = contract.get("autopilot")
    if not isinstance(cfg, dict):
        return env
    for key in (
        "OPENCODE_AUTOPILOT_MODEL",
        "OPENCODE_AUTOPILOT_BASE_URL",
        "OPENCODE_AUTOPILOT_API_KEY",
        "OPENCODE_AUTOPILOT_REVIEW",
        "OPENCODE_AUTOPILOT_EXEC_MODE",
        "OPENCODE_AUTOPILOT_EXEC_BASE_URL",
        "OPENCODE_AUTOPILOT_EXEC_TOKEN",
        "OPENAI_BASE_URL",
    ):
        value = cfg.get(key) if key in cfg else None
        if value is not None:
            env[key] = str(value)
    return env


def run_autopilot(contract: Dict[str, Any], log_file: Optional[str] = None) -> bool:
    root = _repo_root()
    python_exe = _resolve_python(contract)
    state = _resolve_state(contract)
    budget = _resolve_time_budget(contract)
    iterations = _resolve_iterations(contract)

    cmd = [
        python_exe,
        "tools/opencode_autopilot/autopilot.py",
        "--state",
        state,
        "--time-budget-min",
        str(budget),
    ]
    if iterations is not None:
        cmd.extend(["--iterations", str(iterations)])

    env = _build_env(contract)
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            env=env,
            text=True,
            capture_output=True,
        )
    except Exception as exc:
        if log_file:
            Path(log_file).write_text(str(exc), encoding="utf-8")
        return False

    if log_file:
        Path(log_file).write_text(
            "[stdout]\n" + (proc.stdout or "") + "\n\n[stderr]\n" + (proc.stderr or ""),
            encoding="utf-8",
        )

    # Record a small summary into the contract for downstream steps.
    contract["autopilot_result"] = {
        "returncode": proc.returncode,
        "state": state,
        "time_budget_min": budget,
    }
    return proc.returncode == 0


def register_agent() -> Tuple[str, Any]:
    return "autopilot", run_autopilot
