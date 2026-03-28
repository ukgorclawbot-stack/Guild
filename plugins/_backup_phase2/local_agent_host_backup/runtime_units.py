from __future__ import annotations

import json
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


def _unit_meta_path(unit_dir: Path) -> Path:
    return unit_dir / "unit.json"


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _unit_meta_payload(
    *,
    unit_id: str,
    pid: Optional[int],
    started_utc: Optional[str],
    ended_utc: Optional[str],
    exit_code: Optional[int],
    spec: "RuntimeUnitSpec",
) -> dict[str, Any]:
    return {
        "schemaName": "RuntimeUnitMeta",
        "schemaVersion": "1.0.0",
        "unitId": unit_id,
        "pid": pid,
        "startedUtc": started_utc,
        "endedUtc": ended_utc,
        "exitCode": exit_code,
        "spec": {
            "command": spec.command,
            "args": list(spec.args),
            "cwd": spec.cwd,
            "killTree": bool(spec.kill_tree),
            "jobObject": bool(spec.job_object),
            "captureLogs": bool(spec.capture_logs),
        },
    }


def _windows_pid_running(pid: int) -> bool:
    try:
        p = subprocess.run(
            [
                "tasklist",
                "/FI",
                f"PID eq {int(pid)}",
                "/FO",
                "CSV",
                "/NH",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        out = (p.stdout or "").strip()
        if not out:
            return False
        # If not found, tasklist prints an INFO line.
        if out.lower().startswith("info:"):
            return False
        return f'"{int(pid)}"' in out
    except Exception:
        return False


def _pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if _IS_WINDOWS:
        return _windows_pid_running(pid)
    try:
        proc_stat = Path(f"/proc/{int(pid)}/stat")
        if proc_stat.exists():
            parts = proc_stat.read_text(encoding="utf-8", errors="ignore").split()
            if len(parts) > 2 and parts[2] == "Z":
                # Zombie processes are no longer runnable for our purposes.
                return False
        import signal

        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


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
        self._load_from_disk()

    def _load_from_disk(self) -> None:
        # Best-effort: rehydrate unit records from unit.json so stop/status can
        # work across host restarts.
        try:
            for child in self._base_dir.iterdir():
                if not child.is_dir():
                    continue
                meta_path = _unit_meta_path(child)
                if not meta_path.exists():
                    continue
                try:
                    payload = json.loads(meta_path.read_text(encoding="utf-8"))
                except Exception:
                    continue
                unit_id = str(payload.get("unitId") or "").strip()
                pid = payload.get("pid")
                if not unit_id or not isinstance(pid, int):
                    continue
                spec_p = payload.get("spec") or {}
                spec = RuntimeUnitSpec(
                    unit_id=unit_id,
                    command=str(spec_p.get("command") or ""),
                    args=[str(x) for x in (spec_p.get("args") or [])],
                    cwd=str(spec_p.get("cwd") or "") or None,
                    env={},
                    kill_tree=bool(spec_p.get("killTree", True)),
                    job_object=bool(spec_p.get("jobObject", False)),
                    capture_logs=bool(spec_p.get("captureLogs", False)),
                )
                self._units[unit_id] = {
                    "spec": spec,
                    "proc": None,
                    "pid": int(pid),
                    "started_utc": payload.get("startedUtc"),
                    "ended_utc": payload.get("endedUtc"),
                    "exit_code": payload.get("exitCode"),
                    "stdout": None,
                    "stderr": None,
                    "job": None,
                    "log_dir": str(child),
                }
        except Exception:
            return

    def list_unit_ids(self) -> list[str]:
        # Best-effort refresh so disk-persisted units show up.
        with self._lock:
            self._load_from_disk()
            return sorted(self._units.keys())

    def _unit_dir(self, unit_id: str) -> Path:
        return self._base_dir / _safe_unit_id(unit_id)

    def run(
        self, spec: RuntimeUnitSpec, *, timeout_sec: Optional[int] = None
    ) -> RuntimeUnitHandle:
        with self._lock:
            existing = self._units.get(spec.unit_id)
            if existing:
                proc = existing.get("proc")
                if proc is not None and proc.poll() is None:
                    return self.status(spec.unit_id)
                pid = existing.get("pid")
                if isinstance(pid, int) and _pid_running(pid):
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
            pid = int(proc.pid) if proc.pid else None
            self._units[spec.unit_id] = {
                "spec": spec,
                "proc": proc,
                "pid": pid,
                "started_utc": started_utc,
                "ended_utc": None,
                "exit_code": None,
                "stdout": stdout,
                "stderr": stderr,
                "job": job,
                "log_dir": str(unit_dir),
            }

            # Persist metadata (do not persist env values).
            try:
                _atomic_write_json(
                    _unit_meta_path(unit_dir),
                    _unit_meta_payload(
                        unit_id=spec.unit_id,
                        pid=pid,
                        started_utc=started_utc,
                        ended_utc=None,
                        exit_code=None,
                        spec=spec,
                    ),
                )
            except Exception:
                pass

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

            proc = data.get("proc")
            pid = data.get("pid")
            exit_code = None

            if proc is not None:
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
            else:
                if isinstance(pid, int) and _pid_running(pid):
                    state = "running"
                else:
                    state = "exited" if isinstance(pid, int) else "unknown"
                    if state == "exited" and data.get("ended_utc") is None:
                        data["ended_utc"] = _utc_now()

            # Persist best-effort exit transitions.
            if state != "running":
                try:
                    unit_dir = Path(str(data.get("log_dir") or ""))
                    if unit_dir.exists():
                        spec_obj = data.get("spec")
                        if isinstance(spec_obj, RuntimeUnitSpec):
                            _atomic_write_json(
                                _unit_meta_path(unit_dir),
                                _unit_meta_payload(
                                    unit_id=unit_id,
                                    pid=int(pid) if isinstance(pid, int) else None,
                                    started_utc=data.get("started_utc"),
                                    ended_utc=data.get("ended_utc"),
                                    exit_code=data.get("exit_code"),
                                    spec=spec_obj,
                                ),
                            )
                except Exception:
                    pass

            return RuntimeUnitHandle(
                unit_id=unit_id,
                pid=int(pid)
                if isinstance(pid, int)
                else (int(proc.pid) if proc is not None and proc.pid else None),
                started_utc=data.get("started_utc"),
                ended_utc=data.get("ended_utc"),
                exit_code=data.get("exit_code"),
                state=state,
                log_dir=data.get("log_dir"),
            )

    def stop(self, unit_id: str) -> RuntimeUnitHandle:
        with self._lock:
            data = self._units.get(unit_id)
            if data:
                proc = data.get("proc")
                spec: RuntimeUnitSpec = data["spec"]
                job = data.get("job")
                pid = data.get("pid")

        if not data:
            return self.status(unit_id)

        # Best-effort stop.
        if job is not None and spec.kill_tree:
            _windows_terminate_job(job, exit_code=1)
            _windows_close_job(job)
            with self._lock:
                if unit_id in self._units:
                    self._units[unit_id]["job"] = None

        if proc is None:
            if isinstance(pid, int) and pid > 0:
                if _IS_WINDOWS:
                    args = ["taskkill", "/PID", str(int(pid)), "/F"]
                    if spec.kill_tree:
                        args.insert(3, "/T")
                    try:
                        subprocess.run(
                            args,
                            capture_output=True,
                            text=True,
                            timeout=10,
                            check=False,
                        )
                    except Exception:
                        pass
                else:
                    try:
                        import signal

                        os.kill(int(pid), signal.SIGTERM)
                    except Exception:
                        pass
                    if _pid_running(int(pid)):
                        deadline = time.time() + 1.0
                        while time.time() < deadline:
                            if not _pid_running(int(pid)):
                                break
                            time.sleep(0.05)
                    if _pid_running(int(pid)):
                        try:
                            os.kill(int(pid), signal.SIGKILL)
                        except Exception:
                            pass
                        deadline = time.time() + 1.0
                        while time.time() < deadline:
                            if not _pid_running(int(pid)):
                                break
                            time.sleep(0.05)
            return self.status(unit_id)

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

                if data.get("ended_utc") is None:
                    # This is a best-effort stop marker.
                    data["ended_utc"] = _utc_now()

                # Persist stop transition.
                try:
                    unit_dir = Path(str(data.get("log_dir") or ""))
                    if unit_dir.exists():
                        pid2 = data.get("pid")
                        _atomic_write_json(
                            _unit_meta_path(unit_dir),
                            _unit_meta_payload(
                                unit_id=unit_id,
                                pid=int(pid2) if isinstance(pid2, int) else None,
                                started_utc=data.get("started_utc"),
                                ended_utc=data.get("ended_utc"),
                                exit_code=data.get("exit_code"),
                                spec=spec,
                            ),
                        )
                except Exception:
                    pass

        return self.status(unit_id)
