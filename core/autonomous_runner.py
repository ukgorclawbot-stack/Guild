"""
AAS Module Autonomous Runner Framework (Shared)

Provides resource-aware autonomous execution for any AAS module.
Each module imports this and provides its own task definitions.
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class ResourceSample:
    timestamp_utc: str
    cpu_percent: float
    memory_percent: float


@dataclass
class ResourcePolicy:
    threshold_percent: float = 90.0
    consecutive_seconds: int = 30
    clear_below_percent: float = 80.0
    clear_seconds: int = 30
    sample_interval_sec: int = 5


@dataclass
class TaskSpec:
    name: str
    command: list[str]
    heavy: bool
    enabled: bool = True


@dataclass
class TaskResult:
    name: str
    command: list[str]
    heavy: bool
    status: str
    duration_sec: float
    exit_code: int | None = None
    skipped_reason: str | None = None
    stdout_tail: str | None = None
    stderr_tail: str | None = None


@dataclass
class CycleReport:
    module_name: str
    cycle_id: str
    started_utc: str
    finished_utc: str
    profile: str
    throttled: bool
    throttle_reason: str | None
    resource_policy: ResourcePolicy
    resource_samples: list[ResourceSample] = field(default_factory=list)
    tasks: list[TaskResult] = field(default_factory=list)


class WindowsResourceSampler:
    def __init__(self) -> None:
        import ctypes

        self.ctypes = ctypes

        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", ctypes.c_uint32), ("dwHighDateTime", ctypes.c_uint32)]

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_uint32),
                ("dwMemoryLoad", ctypes.c_uint32),
                ("ullTotalPhys", ctypes.c_uint64),
                ("ullAvailPhys", ctypes.c_uint64),
                ("ullTotalPageFile", ctypes.c_uint64),
                ("ullAvailPageFile", ctypes.c_uint64),
                ("ullTotalVirtual", ctypes.c_uint64),
                ("ullAvailVirtual", ctypes.c_uint64),
                ("ullAvailExtendedVirtual", ctypes.c_uint64),
            ]

        self.FILETIME = FILETIME
        self.MEMORYSTATUSEX = MEMORYSTATUSEX
        self.prev_idle: int | None = None
        self.prev_kernel: int | None = None
        self.prev_user: int | None = None

    def _as_u64(self, ft: Any) -> int:
        return (ft.dwHighDateTime << 32) | ft.dwLowDateTime

    def cpu_percent(self) -> float:
        idle = self.FILETIME()
        kernel = self.FILETIME()
        user = self.FILETIME()
        ok = self.ctypes.windll.kernel32.GetSystemTimes(
            self.ctypes.byref(idle), self.ctypes.byref(kernel), self.ctypes.byref(user)
        )
        if not ok:
            return 0.0

        idle_now = self._as_u64(idle)
        kernel_now = self._as_u64(kernel)
        user_now = self._as_u64(user)

        if self.prev_idle is None or self.prev_kernel is None or self.prev_user is None:
            self.prev_idle, self.prev_kernel, self.prev_user = idle_now, kernel_now, user_now
            return 0.0

        idle_delta = idle_now - self.prev_idle
        kernel_delta = kernel_now - self.prev_kernel
        user_delta = user_now - self.prev_user

        self.prev_idle, self.prev_kernel, self.prev_user = idle_now, kernel_now, user_now

        total = kernel_delta + user_delta
        if total <= 0:
            return 0.0
        busy = total - idle_delta
        return max(0.0, min(100.0, (busy / total) * 100.0))

    def memory_percent(self) -> float:
        mem = self.MEMORYSTATUSEX()
        mem.dwLength = self.ctypes.sizeof(self.MEMORYSTATUSEX)
        ok = self.ctypes.windll.kernel32.GlobalMemoryStatusEx(self.ctypes.byref(mem))
        if not ok:
            return 0.0
        return float(mem.dwMemoryLoad)


class ResourceGuard:
    def __init__(self, policy: ResourcePolicy) -> None:
        self.policy = policy
        self._sampler = WindowsResourceSampler() if platform.system().lower() == "windows" else None
        self._above_seconds = 0.0
        self._below_seconds = 0.0
        self._throttled = False
        self._reason: str | None = None

    def sample(self) -> ResourceSample:
        if self._sampler is None:
            cpu = 0.0
            mem = 0.0
        else:
            cpu = self._sampler.cpu_percent()
            mem = self._sampler.memory_percent()

        above = max(cpu, mem) >= self.policy.threshold_percent
        below = max(cpu, mem) < self.policy.clear_below_percent

        if above:
            self._above_seconds += self.policy.sample_interval_sec
            self._below_seconds = 0.0
        elif below:
            self._below_seconds += self.policy.sample_interval_sec
            self._above_seconds = 0.0
        else:
            self._above_seconds = 0.0
            self._below_seconds = 0.0

        if not self._throttled and self._above_seconds >= self.policy.consecutive_seconds:
            self._throttled = True
            self._reason = (
                f"Resource pressure >= {self.policy.threshold_percent:.0f}% for "
                f"{self.policy.consecutive_seconds}s"
            )

        if self._throttled and self._below_seconds >= self.policy.clear_seconds:
            self._throttled = False
            self._reason = None

        return ResourceSample(
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            cpu_percent=round(cpu, 2),
            memory_percent=round(mem, 2),
        )

    @property
    def throttled(self) -> bool:
        return self._throttled

    @property
    def reason(self) -> str | None:
        return self._reason


def run_command(command: list[str], cwd: Path, timeout_sec: int) -> tuple[int, str, str, float]:
    started = time.monotonic()
    proc = subprocess.run(
        command,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    elapsed = time.monotonic() - started
    return proc.returncode, proc.stdout, proc.stderr, elapsed


def tail(text: str, max_chars: int = 2000) -> str:
    if len(text) <= max_chars:
        return text
    return text[-max_chars:]


def write_report(report: CycleReport, runs_dir: Path) -> Path:
    runs_dir.mkdir(parents=True, exist_ok=True)
    out = runs_dir / f"{report.module_name.lower()}_cycle_{report.cycle_id}.json"
    payload = asdict(report)
    payload["resource_policy"] = asdict(report.resource_policy)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out


def run_cycle(
    module_root: Path,
    guard: ResourceGuard,
    report: CycleReport,
    timeout_sec: int,
    skip_heavy_when_throttled: bool,
    throttle_sleep_sec: int,
    tasks: list[TaskSpec],
) -> None:
    for task in tasks:
        sample = guard.sample()
        report.resource_samples.append(sample)

        if skip_heavy_when_throttled and guard.throttled and task.heavy:
            report.tasks.append(
                TaskResult(
                    name=task.name,
                    command=task.command,
                    heavy=task.heavy,
                    status="skipped",
                    duration_sec=0.0,
                    skipped_reason=guard.reason,
                )
            )
            time.sleep(guard.policy.sample_interval_sec)
            continue

        if guard.throttled:
            time.sleep(throttle_sleep_sec)

        try:
            code, out, err, elapsed = run_command(task.command, module_root, timeout_sec)
            report.tasks.append(
                TaskResult(
                    name=task.name,
                    command=task.command,
                    heavy=task.heavy,
                    status="ok" if code == 0 else "failed",
                    duration_sec=round(elapsed, 3),
                    exit_code=code,
                    stdout_tail=tail(out),
                    stderr_tail=tail(err),
                )
            )
        except subprocess.TimeoutExpired as ex:
            report.tasks.append(
                TaskResult(
                    name=task.name,
                    command=task.command,
                    heavy=task.heavy,
                    status="timeout",
                    duration_sec=float(timeout_sec),
                    exit_code=None,
                    stdout_tail=tail((ex.stdout or "") if isinstance(ex.stdout, str) else ""),
                    stderr_tail=tail((ex.stderr or "") if isinstance(ex.stderr, str) else ""),
                )
            )

        time.sleep(guard.policy.sample_interval_sec)


def build_parser(module_name: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=f"Run {module_name} in standalone autonomous mode with resource-aware throttling."
    )
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit.")
    parser.add_argument("--interval-sec", type=int, default=3600, help="Delay between cycles.")
    parser.add_argument("--task-timeout-sec", type=int, default=1800, help="Timeout per task.")
    parser.add_argument("--threshold-percent", type=float, default=90.0, help="Throttle threshold.")
    parser.add_argument("--consecutive-sec", type=int, default=30, help="Consecutive high-usage seconds.")
    parser.add_argument("--sample-interval-sec", type=int, default=5, help="Resource sample interval.")
    parser.add_argument("--clear-below-percent", type=float, default=80.0, help="Clear threshold.")
    parser.add_argument("--clear-seconds", type=int, default=30, help="Consecutive low-usage seconds to clear.")
    parser.add_argument("--throttle-sleep-sec", type=int, default=20, help="Sleep before task when throttled.")
    parser.add_argument("--no-skip-heavy", action="store_true", help="Do not skip heavy tasks while throttled.")
    parser.add_argument("--profile", default="autonomous-v1", help="Profile name.")
    return parser


def execute_autonomous_loop(
    module_name: str,
    module_root: Path,
    task_builder_fn,
    args: argparse.Namespace,
):
    policy = ResourcePolicy(
        threshold_percent=args.threshold_percent,
        consecutive_seconds=args.consecutive_sec,
        clear_below_percent=args.clear_below_percent,
        clear_seconds=args.clear_seconds,
        sample_interval_sec=args.sample_interval_sec,
    )
    guard = ResourceGuard(policy)

    while True:
        cycle_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        started = datetime.now(timezone.utc).isoformat()
        report = CycleReport(
            module_name=module_name,
            cycle_id=cycle_id,
            started_utc=started,
            finished_utc=started,
            profile=args.profile,
            throttled=False,
            throttle_reason=None,
            resource_policy=policy,
        )

        tasks = task_builder_fn(args)
        run_cycle(
            module_root=module_root,
            guard=guard,
            report=report,
            timeout_sec=args.task_timeout_sec,
            skip_heavy_when_throttled=not args.no_skip_heavy,
            throttle_sleep_sec=args.throttle_sleep_sec,
            tasks=tasks,
        )

        report.finished_utc = datetime.now(timezone.utc).isoformat()
        report.throttled = guard.throttled
        report.throttle_reason = guard.reason

        # Write to module's runs/autonomy/ folder
        out = write_report(report, module_root / "runs" / "autonomy")
        print(str(out))

        # Also write to central AAS collection point if it exists
        suite_root = module_root.parent
        if (suite_root / "runs" / "autonomy").exists() or suite_root.name == "AaroneousAutomationSuite":
            central_out = write_report(report, suite_root / "runs" / "autonomy")

        if args.once:
            break

        time.sleep(max(1, args.interval_sec))
