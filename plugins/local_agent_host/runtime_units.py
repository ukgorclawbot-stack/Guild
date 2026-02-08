from __future__ import annotations

import os
import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


_IS_WINDOWS = os.name == "nt"


class _WindowsJob:
    def __init__(self, handle: int):
        self.handle = handle


def _windows_create_job_kill_on_close() -> Optional[_WindowsJob]:
    if not _IS_WINDOWS:
        return None
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        CreateJobObjectW = kernel32.CreateJobObjectW
        CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        CreateJobObjectW.restype = wintypes.HANDLE

        SetInformationJobObject = kernel32.SetInformationJobObject
        SetInformationJobObject.argtypes = [
            wintypes.HANDLE,
            wintypes.INT,
            wintypes.LPVOID,
            wintypes.DWORD,
        ]
        SetInformationJobObject.restype = wintypes.BOOL

        CloseHandle = kernel32.CloseHandle
        CloseHandle.argtypes = [wintypes.HANDLE]
        CloseHandle.restype = wintypes.BOOL

        JobObjectExtendedLimitInformation = 9
        JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        hjob = CreateJobObjectW(None, None)
        if not hjob:
            return None

        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        ok = SetInformationJobObject(
            hjob,
            JobObjectExtendedLimitInformation,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if not ok:
            CloseHandle(hjob)
            return None

        return _WindowsJob(int(hjob))
    except Exception:
        return None


def _windows_close_job(job: _WindowsJob) -> None:
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        CloseHandle = kernel32.CloseHandle
        CloseHandle.argtypes = [wintypes.HANDLE]
        CloseHandle.restype = wintypes.BOOL
        CloseHandle(wintypes.HANDLE(job.handle))
    except Exception:
        return


def _windows_assign_process_to_job(job: _WindowsJob, pid: int) -> bool:
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        OpenProcess = kernel32.OpenProcess
        OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        OpenProcess.restype = wintypes.HANDLE

        AssignProcessToJobObject = kernel32.AssignProcessToJobObject
        AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        AssignProcessToJobObject.restype = wintypes.BOOL

        CloseHandle = kernel32.CloseHandle
        CloseHandle.argtypes = [wintypes.HANDLE]
        CloseHandle.restype = wintypes.BOOL

        PROCESS_TERMINATE = 0x0001
        PROCESS_SET_QUOTA = 0x0100
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        desired_access = (
            PROCESS_TERMINATE | PROCESS_SET_QUOTA | PROCESS_QUERY_LIMITED_INFORMATION
        )
        hproc = OpenProcess(desired_access, False, int(pid))
        if not hproc:
            return False
        try:
            ok = AssignProcessToJobObject(wintypes.HANDLE(job.handle), hproc)
            return bool(ok)
        finally:
            CloseHandle(hproc)
    except Exception:
        return False


def _windows_terminate_job(job: _WindowsJob, exit_code: int = 1) -> bool:
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        TerminateJobObject = kernel32.TerminateJobObject
        TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        TerminateJobObject.restype = wintypes.BOOL
        ok = TerminateJobObject(wintypes.HANDLE(job.handle), int(exit_code))
        return bool(ok)
    except Exception:
        return False


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_unit_id(unit_id: str) -> str:
    # Keep it filesystem-safe and stable.
    cleaned = "".join(ch if (ch.isalnum() or ch in "-_.") else "-" for ch in unit_id)
    cleaned = cleaned.strip("-_.")
    return cleaned or "unit"


@dataclass
class RuntimeUnitSpec:
    unit_id: str
    command: str
    args: list[str]
    cwd: Optional[str]
    env: dict[str, str]
    kill_tree: bool
    job_object: bool
    capture_logs: bool


@dataclass
class RuntimeUnitHandle:
    unit_id: str
    pid: Optional[int]
    started_utc: Optional[str]
    ended_utc: Optional[str]
    exit_code: Optional[int]
    state: str
    log_dir: Optional[str]


class RuntimeUnitRunner:
    """Very small process supervisor for AAS-native runtime units.

    MVP goals:
    - Start/stop/status
    - Kill-tree semantics (Windows best-effort)
    - Log capture to disk
    """

    def __init__(self, base_dir: Path):
        self._base_dir = base_dir
        self._base_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._units: dict[str, dict[str, Any]] = {}

    def _unit_dir(self, unit_id: str) -> Path:
        return self._base_dir / _safe_unit_id(unit_id)

    def run(
        self, spec: RuntimeUnitSpec, *, timeout_sec: Optional[int] = None
    ) -> RuntimeUnitHandle:
        with self._lock:
            existing = self._units.get(spec.unit_id)
            if existing and existing.get("proc") and existing["proc"].poll() is None:
                return self.status(spec.unit_id)

            unit_dir = self._unit_dir(spec.unit_id)
            unit_dir.mkdir(parents=True, exist_ok=True)
            stdout_path = unit_dir / "stdout.log"
            stderr_path = unit_dir / "stderr.log"

            stdout = None
            stderr = None
            if spec.capture_logs:
                stdout = open(stdout_path, "ab")
                stderr = open(stderr_path, "ab")

            env = os.environ.copy()
            env.update({k: str(v) for k, v in (spec.env or {}).items()})
            cwd = spec.cwd or None

            job: Optional[_WindowsJob] = None
            if spec.job_object:
                job = _windows_create_job_kill_on_close()

            try:
                proc = subprocess.Popen(
                    [spec.command, *spec.args],
                    cwd=cwd,
                    env=env,
                    stdout=stdout or subprocess.DEVNULL,
                    stderr=stderr or subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                )
            except Exception:
                if stdout:
                    stdout.close()
                if stderr:
                    stderr.close()
                if job is not None:
                    _windows_close_job(job)
                raise

            if job is not None and proc.pid:
                if not _windows_assign_process_to_job(job, int(proc.pid)):
                    _windows_close_job(job)
                    job = None

            started_utc = _utc_now()
            self._units[spec.unit_id] = {
                "spec": spec,
                "proc": proc,
                "started_utc": started_utc,
                "ended_utc": None,
                "exit_code": None,
                "stdout": stdout,
                "stderr": stderr,
                "job": job,
                "log_dir": str(unit_dir),
            }

        if timeout_sec:
            t = threading.Thread(
                target=self._watch_timeout,
                args=(spec.unit_id, int(timeout_sec)),
                daemon=True,
            )
            t.start()

        return self.status(spec.unit_id)

    def _watch_timeout(self, unit_id: str, timeout_sec: int) -> None:
        time.sleep(max(1, int(timeout_sec)))
        try:
            st = self.status(unit_id)
            if st.state == "running":
                self.stop(unit_id)
        except Exception:
            return

    def status(self, unit_id: str) -> RuntimeUnitHandle:
        with self._lock:
            data = self._units.get(unit_id)
            if not data:
                return RuntimeUnitHandle(
                    unit_id=unit_id,
                    pid=None,
                    started_utc=None,
                    ended_utc=None,
                    exit_code=None,
                    state="unknown",
                    log_dir=None,
                )

            proc: subprocess.Popen = data["proc"]
            exit_code = proc.poll()
            if exit_code is None:
                state = "running"
            else:
                state = "exited"
                data["exit_code"] = int(exit_code)
                if data.get("ended_utc") is None:
                    data["ended_utc"] = _utc_now()
                job = data.get("job")
                if job is not None:
                    _windows_close_job(job)
                    data["job"] = None
                # Close log handles once.
                for k in ("stdout", "stderr"):
                    fh = data.get(k)
                    if fh is not None:
                        try:
                            fh.close()
                        except Exception:
                            pass
                        data[k] = None

            return RuntimeUnitHandle(
                unit_id=unit_id,
                pid=int(proc.pid) if proc.pid else None,
                started_utc=data.get("started_utc"),
                ended_utc=data.get("ended_utc"),
                exit_code=data.get("exit_code"),
                state=state,
                log_dir=data.get("log_dir"),
            )

    def stop(self, unit_id: str) -> RuntimeUnitHandle:
        with self._lock:
            data = self._units.get(unit_id)
            if not data:
                return self.status(unit_id)
            proc: subprocess.Popen = data["proc"]
            spec: RuntimeUnitSpec = data["spec"]
            job = data.get("job")

        # Best-effort stop.
        if job is not None and spec.kill_tree:
            _windows_terminate_job(job, exit_code=1)
            _windows_close_job(job)
            with self._lock:
                if unit_id in self._units:
                    self._units[unit_id]["job"] = None

        if proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=5)
                except Exception:
                    pass

        # Last-resort kill-tree on Windows.
        if _IS_WINDOWS and spec.kill_tree and proc.poll() is None and proc.pid:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(int(proc.pid)), "/T", "/F"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
            except Exception:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                pass

        # Close parent-held log handles even if the process is stubborn.
        with self._lock:
            data = self._units.get(unit_id)
            if data:
                for k in ("stdout", "stderr"):
                    fh = data.get(k)
                    if fh is not None:
                        try:
                            fh.close()
                        except Exception:
                            pass
                        data[k] = None

        return self.status(unit_id)
