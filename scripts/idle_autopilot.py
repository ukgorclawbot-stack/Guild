from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional, Tuple


def _is_windows() -> bool:
    return os.name == "nt"


def _get_idle_seconds_windows() -> Optional[float]:
    # Windows-only: GetLastInputInfo + GetTickCount
    try:
        import ctypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)) == 0:
            return None
        tick = ctypes.windll.kernel32.GetTickCount()
        elapsed_ms = int(tick) - int(info.dwTime)
        if elapsed_ms < 0:
            # TickCount wraps; clamp.
            elapsed_ms = 0
        return float(elapsed_ms) / 1000.0
    except Exception:
        return None


def get_idle_seconds() -> Optional[float]:
    if _is_windows():
        return _get_idle_seconds_windows()
    return None


def get_resource_snapshot() -> Tuple[Optional[float], Optional[float]]:
    """Return (cpu_percent, mem_percent) if psutil available, else (None, None)."""

    try:
        import psutil  # type: ignore

        cpu = float(psutil.cpu_percent(interval=1.0))
        mem = float(psutil.virtual_memory().percent)
        return cpu, mem
    except Exception:
        return None, None


def _touch_stop(repo_root: Path) -> None:
    stop_path = repo_root / ".opencode" / "STOP"
    stop_path.parent.mkdir(parents=True, exist_ok=True)
    stop_path.write_text("stop\n", encoding="utf-8")


def _clear_stop(repo_root: Path) -> None:
    stop_path = repo_root / ".opencode" / "STOP"
    try:
        stop_path.unlink()
    except FileNotFoundError:
        pass


def run_autopilot_once(
    *,
    repo_root: Path,
    python_exe: str,
    state: str,
    time_budget_min: int,
    iterations: Optional[int],
    env_overrides: dict[str, str],
    monitor_idle: bool,
    idle_threshold_sec: int,
    poll_sec: int,
) -> int:
    cmd = [
        python_exe,
        str(repo_root / "tools" / "opencode_autopilot" / "autopilot.py"),
        "--state",
        state,
        "--time-budget-min",
        str(time_budget_min),
    ]
    if iterations is not None:
        cmd.extend(["--iterations", str(iterations)])

    env = os.environ.copy()
    env.update(env_overrides)

    proc = subprocess.Popen(cmd, cwd=str(repo_root), env=env)
    try:
        if not monitor_idle:
            return int(proc.wait())

        while True:
            rc = proc.poll()
            if rc is not None:
                return int(rc)
            idle = get_idle_seconds()
            if idle is not None and idle < float(idle_threshold_sec):
                # User became active; request a clean stop.
                _touch_stop(repo_root)
            time.sleep(max(1, int(poll_sec)))
    finally:
        # Clear stop signal so future runs don't immediately stop.
        _clear_stop(repo_root)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run AAS autopilot only when the machine is idle."
    )
    parser.add_argument("--repo-root", default=".")
    parser.add_argument(
        "--python",
        default=os.getenv("OPENCODE_AUTOPILOT_PYTHON")
        or os.getenv("PYTHON")
        or sys.executable,
    )
    parser.add_argument(
        "--state",
        default=".opencode/states/refactor_web_server.state.json",
    )
    parser.add_argument("--time-budget-min", type=int, default=60)
    parser.add_argument("--iterations", type=int, default=None)
    parser.add_argument("--idle-seconds", type=int, default=600)
    parser.add_argument("--poll-seconds", type=int, default=15)
    parser.add_argument(
        "--max-cpu",
        type=float,
        default=70.0,
        help="If psutil is installed, only run when CPU%% is <= max-cpu.",
    )
    parser.add_argument(
        "--max-mem",
        type=float,
        default=85.0,
        help="If psutil is installed, only run when RAM%% is <= max-mem.",
    )
    parser.add_argument(
        "--monitor-idle",
        action="store_true",
        default=True,
        help="While autopilot runs, stop it when user becomes active.",
    )
    parser.add_argument(
        "--no-monitor-idle",
        dest="monitor_idle",
        action="store_false",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        default=False,
        help="Run a single idle-triggered cycle, then exit.",
    )

    # Pass-through env knobs
    parser.add_argument("--llm-base-url", default=None)
    parser.add_argument("--llm-token", default=None)
    parser.add_argument("--exec-mode", default=None)
    parser.add_argument("--exec-base-url", default=None)
    parser.add_argument("--exec-token", default=None)

    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()

    env_overrides: dict[str, str] = {}
    if args.llm_base_url:
        env_overrides["OPENCODE_AUTOPILOT_BASE_URL"] = str(args.llm_base_url)
    if args.llm_token:
        env_overrides["OPENCODE_AUTOPILOT_LLM_TOKEN"] = str(args.llm_token)
    if args.exec_mode:
        env_overrides["OPENCODE_AUTOPILOT_EXEC_MODE"] = str(args.exec_mode)
    if args.exec_base_url:
        env_overrides["OPENCODE_AUTOPILOT_EXEC_BASE_URL"] = str(args.exec_base_url)
    if args.exec_token:
        env_overrides["OPENCODE_AUTOPILOT_EXEC_TOKEN"] = str(args.exec_token)

    if not (repo_root / "tools" / "opencode_autopilot" / "autopilot.py").exists():
        raise SystemExit("Missing tools/opencode_autopilot/autopilot.py")

    if not _is_windows():
        raise SystemExit("Idle detection is currently Windows-only in this script.")

    while True:
        idle = get_idle_seconds()
        cpu, mem = get_resource_snapshot()
        can_run_idle = idle is not None and idle >= float(args.idle_seconds)
        can_run_cpu = cpu is None or cpu <= float(args.max_cpu)
        can_run_mem = mem is None or mem <= float(args.max_mem)

        if can_run_idle and can_run_cpu and can_run_mem:
            rc = run_autopilot_once(
                repo_root=repo_root,
                python_exe=str(args.python),
                state=str(args.state),
                time_budget_min=int(args.time_budget_min),
                iterations=args.iterations,
                env_overrides=env_overrides,
                monitor_idle=bool(args.monitor_idle),
                idle_threshold_sec=int(args.idle_seconds),
                poll_sec=int(args.poll_seconds),
            )
            if args.once:
                return int(rc)
            # Small backoff between cycles.
            time.sleep(max(5, int(args.poll_seconds)))
        else:
            if args.once:
                return 0
            time.sleep(max(5, int(args.poll_seconds)))


if __name__ == "__main__":
    raise SystemExit(main())
