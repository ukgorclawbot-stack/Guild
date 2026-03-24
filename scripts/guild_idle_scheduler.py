from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional, Tuple
from urllib.request import Request, urlopen


_DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_DEFAULT_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_DEFAULT_REPO_ROOT))

# Import Policy Orchestrator (Phase 1 integration)
try:
    from uaf.policy_orchestrator import (
        PolicyOrchestrator,
        TaskMetadata,
        TaskComplexity,
        RoutingProfile,
        Deadline,
        EscalationError,
    )

    POLICY_ORCHESTRATOR_AVAILABLE = True
except ImportError:
    POLICY_ORCHESTRATOR_AVAILABLE = False

try:
    from uaf.orchestrator_telemetry import get_orchestrator_telemetry

    TELEMETRY_AVAILABLE = True
except ImportError:
    TELEMETRY_AVAILABLE = False

try:
    import nats

    NATS_AVAILABLE = True
except ImportError:
    NATS_AVAILABLE = False

try:
    from jsonschema import Draft202012Validator

    JSONSCHEMA_AVAILABLE = True
except ImportError:
    JSONSCHEMA_AVAILABLE = False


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


_GIT_EXE: Optional[str] = None


def _resolve_git_exe() -> str:
    global _GIT_EXE
    if _GIT_EXE:
        return _GIT_EXE

    import shutil

    found = shutil.which("git")
    if found:
        _GIT_EXE = "git"
        return "git"

    if _is_windows():
        candidates = [
            r"C:\Program Files\Git\cmd\git.exe",
            r"C:\Program Files\Git\bin\git.exe",
            r"C:\Program Files (x86)\Git\cmd\git.exe",
            r"C:\Program Files (x86)\Git\bin\git.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\cmd\git.exe"),
        ]

        # Fallback to GitKraken's internal git if available
        gk_root = os.path.expandvars(r"%LOCALAPPDATA%\gitkraken")
        if os.path.exists(gk_root):
            try:
                for entry in os.listdir(gk_root):
                    if entry.startswith("app-"):
                        candidates.append(
                            os.path.join(
                                gk_root,
                                entry,
                                "resources",
                                "app.asar.unpacked",
                                "git",
                                "cmd",
                                "git.exe",
                            )
                        )
            except Exception:
                pass

        for c in candidates:
            if os.path.exists(c):
                _GIT_EXE = c
                return c

    _GIT_EXE = "git"
    return "git"


def _run_git(
    repo_root: Path, args: list[str], *, check: bool = True
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_resolve_git_exe(), *args],
        cwd=str(repo_root),
        text=True,
        capture_output=True,
        check=check,
    )


def _git_stdout(repo_root: Path, args: list[str]) -> str:
    p = _run_git(repo_root, args, check=True)
    return (p.stdout or "").strip()


def _is_worktree_clean(repo_root: Path) -> bool:
    out = _git_stdout(repo_root, ["status", "--porcelain=v1"])
    return out.strip() == ""


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _slot_state_path(repo_root: Path, slot: int) -> Path:
    return (
        repo_root
        / ".opencode"
        / "runs"
        / "scheduler"
        / "slots"
        / f"slot-{int(slot)}.json"
    )


def _load_slot_state(repo_root: Path, slot: int) -> dict[str, Any]:
    path = _slot_state_path(repo_root, slot)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_slot_state(repo_root: Path, slot: int, payload: dict[str, Any]) -> None:
    path = _slot_state_path(repo_root, slot)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _clear_slot_state(repo_root: Path, slot: int) -> None:
    path = _slot_state_path(repo_root, slot)
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def _heartbeat_path(repo_root: Path, slot: int) -> Path:
    return (
        repo_root
        / ".opencode"
        / "runs"
        / "scheduler"
        / "heartbeats"
        / f"slot-{int(slot)}.json"
    )


def _write_heartbeat(
    repo_root: Path,
    slot: int,
    status: str,
    *,
    detail: Optional[str] = None,
    task_id: Optional[str] = None,
    branch: Optional[str] = None,
) -> None:
    path = _heartbeat_path(repo_root, slot)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "slot": int(slot),
        "status": str(status),
        "ts": time.time(),
        "pid": os.getpid(),
    }
    if detail:
        payload["detail"] = str(detail)
    if task_id:
        payload["task_id"] = str(task_id)
    if branch:
        payload["branch"] = str(branch)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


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


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def _utc_iso() -> str:
    return f"{datetime.utcnow().isoformat()}Z"


def _validate_outcome_record_schema(repo_root: Path, record: dict[str, Any]) -> bool:
    if not JSONSCHEMA_AVAILABLE:
        return True
    schema_path = (
        repo_root
        / "Library"
        / "contracts"
        / "runtime"
        / "outcome_record.v1.schema.json"
    )
    if not schema_path.exists():
        return True
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator(schema).validate(record)
        return True
    except Exception:
        return False


def _emit_outcome_record(
    *,
    repo_root: Path,
    slot_state: dict[str, Any],
    slot: int,
    task_id: str,
    actor: str,
    rc: int,
    done: bool,
) -> dict[str, Any]:
    records_dir = (
        repo_root
        / ".opencode"
        / "runs"
        / "orchestration"
        / "records"
        / "outcome"
    )
    records_dir.mkdir(parents=True, exist_ok=True)

    work_packet_id = str(slot_state.get("work_packet_id") or "").strip()
    if not work_packet_id:
        work_packet_id = _new_id("wpk")
        slot_state["work_packet_id"] = work_packet_id

    task_artifact_dir = _task_artifact_dir(repo_root, task_id)
    artifact_refs: list[str] = []
    for candidate in ["DONE.md", "PAUSE_REPORT.md"]:
        p = task_artifact_dir / candidate
        if p.exists():
            try:
                artifact_refs.append(str(p.relative_to(repo_root)).replace("\\", "/"))
            except Exception:
                artifact_refs.append(str(p))

    if int(rc) == 0 and bool(done):
        result = "success"
        quality_signal = "good"
    elif int(rc) == 0 and not bool(done):
        result = "partial"
        quality_signal = "acceptable"
    else:
        result = "failure"
        quality_signal = "needs_review"

    outcome_id = _new_id("out")
    record: dict[str, Any] = {
        "schema_version": 1,
        "outcome_id": outcome_id,
        "work_packet_id": work_packet_id,
        "reported_by": "guild",
        "reported_at_utc": _utc_iso(),
        "result": result,
        "quality_signal": quality_signal,
        "summary": f"slot={int(slot)} task={task_id} actor={actor} rc={int(rc)} done={bool(done)}",
        "artifact_refs": artifact_refs,
        "follow_up_needed": not bool(done),
        "follow_up_frontier": "orchestration" if not bool(done) else "delivery",
        "correlation_id": _new_id("corr"),
    }
    if int(rc) != 0:
        record["failure_reason"] = f"autopilot_exit_code_{int(rc)}"

    is_valid = _validate_outcome_record_schema(repo_root, record)
    if is_valid:
        (records_dir / f"{outcome_id}.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
    else:
        invalid_dir = records_dir / "invalid"
        invalid_dir.mkdir(parents=True, exist_ok=True)
        (invalid_dir / f"{outcome_id}.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
        print(f"[Outcome] schema validation failed for {outcome_id}; wrote to {invalid_dir}")
    return record


async def _publish_outcome_record_nats_async(
    *,
    nats_url: str,
    record: dict[str, Any],
) -> bool:
    if not NATS_AVAILABLE:
        return False

    client = None
    try:
        client = await nats.connect(str(nats_url))
        envelope = {
            "schemaName": "aas-comm-envelope",
            "schemaVersion": "1.0.0",
            "kind": "orchestration.record.outcome.v1",
            "topic": "aas.orchestration.records.outcome.v1",
            "message_id": _new_id("msg"),
            "emitted_utc": _utc_iso(),
            "trace_id": f"trace-{time.time()}",
            "payload": record,
            "source": {
                "module_id": "guild-idle-scheduler",
                "host": os.getenv("COMPUTERNAME", "unknown"),
            },
        }
        await client.publish(
            "aas.orchestration.records.outcome.v1",
            json.dumps(envelope).encode("utf-8"),
        )
        return True
    except Exception:
        return False
    finally:
        if client is not None:
            try:
                await client.close()
            except Exception:
                pass


def _publish_outcome_record_nats(
    *,
    repo_root: Path,
    enabled: bool,
    nats_url: str,
    record: dict[str, Any],
) -> bool:
    if not enabled:
        return False
    if not _validate_outcome_record_schema(repo_root, record):
        return False
    try:
        return bool(
            asyncio.run(
                _publish_outcome_record_nats_async(
                    nats_url=nats_url,
                    record=record,
                )
            )
        )
    except Exception:
        return False


def _decide_policy(
    repo_root: Path, task_id: str, title: str
) -> tuple[Optional[str], Optional[list[str]], Optional[list[str]]]:
    """
    Invoke policy orchestrator to get model selection and mandatory gates.

    Phase 1-2: Basic integration that infers complexity from task title.
    Phase 3: Returns (model, fallback_chain, mandatory_gates) or (None, None, None) if orchestrator unavailable.
    """
    if not POLICY_ORCHESTRATOR_AVAILABLE:
        return None, None, None

    # Phase 1: Simple heuristics to infer complexity from title
    title_lower = title.lower()
    if any(word in title_lower for word in ["refactor", "architecture", "design", "migrate"]):
        complexity = TaskComplexity.HARD
    elif any(word in title_lower for word in ["fix", "bug", "issue", "test"]):
        complexity = TaskComplexity.SIMPLE
    else:
        complexity = TaskComplexity.MEDIUM

    # Infer routing profile (default: economy-first)
    profile = RoutingProfile.ECONOMY_FIRST

    # Infer repo type from repo_root
    repo_type = "python"  # Default; can be enhanced later

    task_metadata = TaskMetadata(
        complexity=complexity,
        profile=profile,
        repo_type=repo_type,
        budget_ceiling=1.0,
        task_id=task_id,
        tenant_id="default",
    )

    try:
        # Phase 3: Pass library_root for gate schema reading
        library_root = repo_root / "Library" if (repo_root / "Library").exists() else None
        orchestrator = PolicyOrchestrator(
            merlin_root=repo_root / "Merlin",
            library_root=library_root,
        )
        decision = orchestrator.decide(task_metadata)

        print(f"[Policy] Task {task_id}: {decision.model} (estimated ${decision.estimated_cost:.2f})")
        print(f"[Policy] Fallback chain: {', '.join(decision.fallback_chain)}")
        
        # Phase 3: Convert Gate objects to command strings for autopilot
        gate_commands = []
        if decision.gate_bundle:
            for gate in decision.gate_bundle:
                # Handle both Gate objects and string gates (backward compat)
                if hasattr(gate, 'command'):
                    # Gate object: format as "command arg1 arg2 ..."
                    cmd_parts = [gate.command] + (gate.args or [])
                    gate_commands.append(" ".join(cmd_parts))
                else:
                    # String gate (Phase 1-2 fallback)
                    gate_commands.append(str(gate))
        
        print(f"[Policy] Mandatory gates: {', '.join([getattr(g, 'name', str(g)) for g in decision.gate_bundle])}")

        if TELEMETRY_AVAILABLE:
            telemetry = get_orchestrator_telemetry()
            telemetry.emit_routing_decision(
                task_id=task_id,
                policy_profile=decision.routing_profile.value,
                selected_model=decision.model,
                fallback_chain=decision.fallback_chain,
                estimated_cost=decision.estimated_cost,
                repo_type=task_metadata.repo_type,
                result="scheduler_dispatched",
            )

        return decision.model, decision.fallback_chain, gate_commands
    except EscalationError as e:
        print(f"[Policy] Escalation required for task {task_id}: {e.reason}")
        print(f"[Policy] Escalation type: {e.escalation_type}")
        if TELEMETRY_AVAILABLE:
            telemetry = get_orchestrator_telemetry()
            telemetry.emit_routing_decision(
                task_id=task_id,
                policy_profile=profile.value,
                selected_model="",
                fallback_chain=[],
                repo_type=task_metadata.repo_type,
                result=f"escalated:{e.escalation_type}",
            )
        # Phase 1: Don't block on escalation; proceed without override
        return None, None, None
    except Exception as e:
        print(f"[Policy] Error in policy orchestrator: {e}")
        return None, None, None


def _acquire_lock(repo_root: Path, lock_name: str) -> Optional[Path]:
    """Best-effort lock via exclusive create.

    Returns the lock path if acquired, else None.
    """

    # Put locks under .opencode/runs/ so the default repo .gitignore ignores them.
    lock_dir = repo_root / ".opencode" / "runs" / "locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_path = lock_dir / f"{lock_name}.lock"
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        try:
            payload = {
                "pid": os.getpid(),
                "ts": time.time(),
                "argv": sys.argv,
            }
            os.write(fd, (json.dumps(payload) + "\n").encode("utf-8"))
        finally:
            os.close(fd)
        return lock_path
    except FileExistsError:
        return None


def _release_lock(lock_path: Optional[Path]) -> None:
    if not lock_path:
        return
    try:
        lock_path.unlink()
    except FileNotFoundError:
        pass


def _safe_branch_name(task_id: str) -> str:
    # Keep it simple and filesystem-friendly.
    cleaned = "".join(ch if (ch.isalnum() or ch in "-_/.") else "-" for ch in task_id)
    cleaned = cleaned.strip("-/.")
    return cleaned.lower() or "task"


def _default_base_ref(repo_root: Path) -> str:
    for candidate in ("main", "master"):
        p = _run_git(
            repo_root, ["show-ref", "--verify", f"refs/heads/{candidate}"], check=False
        )
        if p.returncode == 0:
            return candidate
    return "HEAD"


def _ensure_branch(repo_root: Path, *, branch: str, base_ref: str) -> None:
    existing = _run_git(repo_root, ["branch", "--list", branch], check=False)
    if (existing.stdout or "").strip():
        return
    # Create branch without checking it out (keeps the current worktree untouched).
    _run_git(repo_root, ["branch", branch, base_ref], check=True)


def _worktree_add(repo_root: Path, *, path: Path, branch: str) -> None:
    _ensure_dir(path.parent)
    if path.exists():
        return
    _run_git(repo_root, ["worktree", "add", str(path), branch], check=True)


def _worktree_checkout(worktree_root: Path, *, branch: str) -> None:
    _run_git(worktree_root, ["checkout", branch], check=True)


def _looks_like_worktree_dir(path: Path) -> bool:
    # In a git worktree, `.git` is typically a file pointing at the real gitdir.
    return (path / ".git").exists()


def _prepare_slot_worktree(
    *,
    repo_root: Path,
    slot: int,
    branch: str,
    worktree_root: Optional[str],
) -> Path:
    if worktree_root:
        wt_root = Path(str(worktree_root)).resolve()
    else:
        wt_root = (repo_root / "worktrees" / f"autopilot-slot-{int(slot)}").resolve()

    if wt_root.exists():
        if not _looks_like_worktree_dir(wt_root):
            raise RuntimeError(
                f"Worktree path exists but is not a git worktree: {wt_root}"
            )
        # Reuse existing slot worktree, but require it to be clean.
        if not _is_worktree_clean(wt_root):
            raise RuntimeError(f"Slot worktree is not clean: {wt_root}")
        _worktree_checkout(wt_root, branch=branch)
        return wt_root

    _worktree_add(repo_root, path=wt_root, branch=branch)
    return wt_root


def _ensure_task_files(
    *,
    run_root: Path,
    artifact_root: Path,
    task_id: str,
    title: str,
    sources_raw: str,
    time_budget_minutes: int,
    max_iterations: int,
) -> tuple[str, str]:
    sources = _collect_source_paths(
        run_root=run_root,
        artifact_root=artifact_root,
        sources_raw=sources_raw,
    )
    objective_file = _write_task_objective(
        run_root,
        artifact_root=artifact_root,
        task_id=task_id,
        title=title,
        sources=sources,
    )
    tmpl = _load_state_template(run_root)
    base_allow = list(tmpl.get("allow_paths") or [])
    allow_paths = _compute_allow_paths(
        title=title, base_allow_paths=base_allow, sources=sources
    )
    state_file = _write_task_state(
        run_root,
        task_id=task_id,
        objective_file=objective_file,
        allow_paths=allow_paths,
        time_budget_minutes=int(time_budget_minutes),
        max_iterations=int(max_iterations),
    )
    return objective_file, state_file


def _load_state_template(repo_root: Path) -> dict[str, Any]:
    path = repo_root / ".opencode" / "autopilot_state.template.json"
    if not path.exists():
        path = _DEFAULT_REPO_ROOT / ".opencode" / "autopilot_state.template.json"

    if not path.exists():
        raise FileNotFoundError(f"Autopilot state template not found at {path}")

    return json.loads(path.read_text(encoding="utf-8"))


def _looks_like_docs_task(title: str) -> bool:
    t = (title or "").strip().lower()
    if "docs/" in t:
        return True
    if t.endswith(".md"):
        return True
    if "documentation" in t or "readme" in t or "getting started" in t:
        return True
    return False


def _split_sources(raw: str) -> list[str]:
    if not raw:
        return []
    parts = [p.strip() for p in str(raw).split(",")]
    return [p for p in parts if p]


def _normalize_source_path(p: str) -> str:
    p = str(p or "").strip().replace("\\", "/")
    if p.startswith("./"):
        p = p[2:]
    if p.startswith("AaroneousAutomationSuite/"):
        p = p[len("AaroneousAutomationSuite/") :]
    return p.strip().lstrip("/")


def _resolve_source_file(
    *, run_root: Path, artifact_root: Path, canonical_path: str
) -> Optional[Path]:
    p = str(canonical_path or "").strip().replace("\\", "/")
    if not p:
        return None
    # Skip secrets and env files.
    if p == ".env" or p.startswith(".env."):
        return None
    if p.startswith("secrets/"):
        return None

    if p.startswith("artifacts/"):
        candidate = artifact_root / p
    else:
        candidate = run_root / p
    if candidate.exists() and candidate.is_file():
        return candidate
    return None


def _expand_source_hints(
    *, run_root: Path, artifact_root: Path, canonical_path: str
) -> list[str]:
    """If a source is a deprecated redirect stub, add the referenced targets."""

    p = str(canonical_path or "").strip().replace("\\", "/")
    resolved = _resolve_source_file(
        run_root=run_root, artifact_root=artifact_root, canonical_path=p
    )
    if resolved is None:
        return []
    try:
        content = resolved.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return []

    out: list[str] = []
    patterns = [
        r"consolidated into `([^`]+)`",
        r"Guild master roadmap lives at `([^`]+)`",
        r"\*\*Original file\*\*:\s*`([^`]+)`",
        r"\*\*Archived to\*\*:\s*`([^`]+)`",
    ]
    for pat in patterns:
        for m in re.finditer(pat, content, flags=re.IGNORECASE):
            target = _normalize_source_path(m.group(1))
            if not target:
                continue
            out.append(target)
    return out


def _collect_source_paths(
    *, run_root: Path, artifact_root: Path, sources_raw: str
) -> list[str]:
    out: list[str] = []
    for raw in _split_sources(sources_raw):
        p = _normalize_source_path(raw)
        if not p:
            continue
        if _resolve_source_file(
            run_root=run_root, artifact_root=artifact_root, canonical_path=p
        ):
            out.append(p)
            # Expand common "redirect" stubs (deprecated roadmap files).
            for hint in _expand_source_hints(
                run_root=run_root, artifact_root=artifact_root, canonical_path=p
            ):
                if hint and hint not in out:
                    if _resolve_source_file(
                        run_root=run_root,
                        artifact_root=artifact_root,
                        canonical_path=hint,
                    ):
                        out.append(hint)
    return out


def _excerpt_text_around_match(
    text: str, needle: str, *, context_lines: int = 16, max_lines: int = 120
) -> str:
    if not text:
        return ""
    lines = text.splitlines()
    needle_l = needle.lower()
    hit = None
    for idx, ln in enumerate(lines):
        if needle_l in ln.lower():
            hit = idx
            break
    if hit is None:
        return "\n".join(lines[:max_lines])
    start = max(0, hit - context_lines)
    end = min(len(lines), hit + context_lines + 1)
    snippet = lines[start:end]
    if len(snippet) > max_lines:
        snippet = snippet[:max_lines]
    return "\n".join(snippet)


def _source_context_block(
    *, run_root: Path, artifact_root: Path, task_id: str, title: str, sources: list[str]
) -> str:
    if not sources:
        return ""
    blocks: list[str] = []
    # Hard caps to keep objective sizes reasonable.
    total_chars = 0
    max_total_chars = 8000
    max_per_file_chars = 2200
    for rel in sources[:6]:
        resolved = _resolve_source_file(
            run_root=run_root, artifact_root=artifact_root, canonical_path=rel
        )
        if resolved is None:
            continue
        try:
            content = resolved.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue

        excerpt = ""
        if task_id:
            excerpt = _excerpt_text_around_match(content, task_id)
        if not excerpt and title:
            excerpt = _excerpt_text_around_match(content, title)
        if not excerpt:
            excerpt = "\n".join(content.splitlines()[:80])
        excerpt = excerpt.strip()
        if not excerpt:
            continue
        if len(excerpt) > max_per_file_chars:
            excerpt = excerpt[:max_per_file_chars].rstrip() + "\n..."

        chunk = f"### {rel}\n\n```text\n{excerpt}\n```"
        if total_chars + len(chunk) > max_total_chars:
            break
        blocks.append(chunk)
        total_chars += len(chunk)

    if not blocks:
        return ""
    return "\n\n".join(blocks)


def _compute_allow_paths(
    *, title: str, base_allow_paths: list[str], sources: list[str]
) -> list[str]:
    docs_hint = _looks_like_docs_task(title) or any(
        p.startswith("docs/") for p in sources
    )
    if docs_hint:
        # Keep objective/state edits within docs + basic project metadata.
        return [
            "docs/",
            "README.md",
            "CONTRIBUTING.md",
            ".gitignore",
        ]
    return list(base_allow_paths)


def _task_run_dir(run_root: Path, task_id: str) -> Path:
    return run_root / ".opencode" / "runs" / "tasks" / _safe_branch_name(task_id)


def _write_task_objective(
    objective_root: Path,
    *,
    artifact_root: Path,
    task_id: str,
    title: str,
    sources: list[str],
) -> str:
    # Put generated files under .opencode/runs/ so they are ignored on branches
    # that only ignore the default autopilot audit directory.
    obj_dir = _task_run_dir(objective_root, task_id)
    obj_dir.mkdir(parents=True, exist_ok=True)
    path = obj_dir / "objective.md"

    done_abs = artifact_root / "artifacts" / "guild" / task_id / "DONE.md"
    pause_abs = artifact_root / "artifacts" / "guild" / task_id / "PAUSE_REPORT.md"
    done_marker = Path(os.path.relpath(done_abs, start=objective_root)).as_posix()
    pause_marker = Path(os.path.relpath(pause_abs, start=objective_root)).as_posix()

    sources_lines: list[str] = []
    if sources:
        sources_lines = ["## Sources", ""] + [f"- `{p}`" for p in sources] + [""]

    context_block = _source_context_block(
        run_root=objective_root,
        artifact_root=artifact_root,
        task_id=task_id,
        title=title,
        sources=sources,
    )
    context_lines: list[str] = []
    if context_block:
        context_lines = ["## Context (Excerpts)", "", context_block, ""]

    content = "\n".join(
        [
            f"# Task Objective: {task_id}",
            "",
            f"Title: {title}",
            "",
            *sources_lines,
            *context_lines,
            "## Goal",
            "",
            "Implement the task in a small, safe batch. Prefer behavior-preserving refactors and minimal diffs.",
            "",
            "## Non-Negotiable Invariants",
            "",
            "- Keep these import surfaces stable:",
            "  - `core.web_server.create_app`",
            "  - `from core.managers import ManagerHub`",
            "  - `from core.config import load_config, AASConfig`",
            "- Architecture boundaries must remain clean:",
            "  - Core must not import plugins; plugins must not import each other.",
            "- Do not commit secrets (`.env`, keys, tokens).",
            "",
            "## Working Style",
            "",
            "- Keep commits small (<= 10 files changed, <= ~400 net lines).",
            "- If the task is ambiguous, requires credentials, or needs product decisions: pause and write a short report.",
            "- When you believe the task is complete, write a completion marker (this path is gitignored):",
            f"  - `{done_marker}`",
            "- If you must pause, write a pause report (this path is gitignored):",
            f"  - `{pause_marker}`",
            "",
        ]
    )
    path.write_text(content + "\n", encoding="utf-8")
    return path.as_posix()


def _task_artifact_dir(artifact_root: Path, task_id: str) -> Path:
    return artifact_root / "artifacts" / "guild" / task_id


def _is_task_done(artifact_root: Path, task_id: str) -> bool:
    return (_task_artifact_dir(artifact_root, task_id) / "DONE.md").exists()


def _copy_pause_report(*, run_root: Path, artifact_root: Path, task_id: str) -> None:
    paused_path = run_root / ".opencode" / "PAUSED.md"
    if not paused_path.exists():
        return
    try:
        content = paused_path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return
    dest = _task_artifact_dir(artifact_root, task_id) / "PAUSE_REPORT.md"
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        dest.write_text(content, encoding="utf-8")
    except Exception:
        return


def _write_task_state(
    repo_root: Path,
    *,
    task_id: str,
    objective_file: str,
    allow_paths: list[str],
    time_budget_minutes: int,
    max_iterations: int,
) -> str:
    state_dir = _task_run_dir(repo_root, task_id)
    state_dir.mkdir(parents=True, exist_ok=True)
    path = state_dir / "state.json"

    tmpl = _load_state_template(repo_root)
    tmpl["objective_file"] = objective_file
    tmpl["allow_paths"] = allow_paths
    tmpl["time_budget_minutes"] = int(time_budget_minutes)
    tmpl["max_iterations"] = int(max_iterations)

    path.write_text(json.dumps(tmpl, indent=2) + "\n", encoding="utf-8")
    return path.as_posix()


def _select_next_task(
    *,
    tasks: list[dict[str, Any]],
    status_map: dict[str, str],
    actor_name: str,
    allowed_priorities: set[str],
    require_unassigned: bool,
) -> Optional[dict[str, Any]]:
    priority_order = {"urgent": 0, "high": 1, "medium": 2, "low": 3}
    eligible: list[dict[str, Any]] = []
    actor_norm = actor_name.strip().lower()

    for t in tasks:
        if str(t.get("status") or "").strip().lower() != "queued":
            continue

        pr = str(t.get("priority") or "").strip().lower()
        if allowed_priorities and pr not in allowed_priorities:
            continue

        if require_unassigned:
            assignee = str(t.get("assignee") or "").strip().lower()
            if assignee not in {"", "-", "unassigned", actor_norm}:
                continue

        deps = str(t.get("depends_on") or "").strip()
        if deps and deps != "-":
            dep_ids = [d.strip() for d in deps.split(",") if d.strip()]
            unmet = [
                d
                for d in dep_ids
                if str(status_map.get(d) or "").strip().lower() != "done"
            ]
            if unmet:
                continue

        eligible.append(t)

    if not eligible:
        return None

    eligible.sort(
        key=lambda x: (
            priority_order.get(str(x.get("priority") or "").strip().lower(), 9),
            int(x.get("index") or 0),
        )
    )
    return eligible[0]


def _claim_task_markdown(
    repo_root: Path,
    *,
    board_path: str,
    task_id: str,
    actor_name: str,
) -> bool:
    # Use GuildManager for consistent parsing + write formatting.
    from core.guild_manager import GuildManager

    gm = GuildManager(task_board_path=board_path, artifact_dir="artifacts/guild")
    return gm.update_task_fields(
        task_id, {"status": "In Progress", "assignee": actor_name}
    )


def _run_autopilot_once(
    *,
    repo_root: Path,
    python_exe: str,
    state: str,
    time_budget_min: int,
    iterations: int,
    env_overrides: dict[str, str],
    monitor_idle: bool,
    idle_threshold_sec: int,
    poll_sec: int,
    model_override: Optional[str] = None,
    fallback_chain: Optional[list[str]] = None,
    mandatory_gates: Optional[list[str]] = None,
) -> int:
    """
    Run autopilot once with optional model override and mandatory gates from policy orchestrator.

    Phase 1: Added model_override and fallback_chain parameters.
    Phase 3: Added mandatory_gates parameter (prepended to acceptance_gate).
    If provided, these will be passed to autopilot via environment variables.
    """
    cmd = [
        python_exe,
        str(repo_root / "tools" / "opencode_autopilot" / "autopilot.py"),
        "--state",
        state,
        "--time-budget-min",
        str(time_budget_min),
        "--iterations",
        str(iterations),
    ]

    env = os.environ.copy()
    env.update(env_overrides)

    # Phase 1: Pass model selection to autopilot via env vars
    if model_override:
        env["OPENCODE_AUTOPILOT_MODEL_OVERRIDE"] = model_override
    if fallback_chain:
        env["OPENCODE_AUTOPILOT_FALLBACK_CHAIN"] = ",".join(fallback_chain)
    
    # Phase 3: Pass mandatory gates to autopilot via env var
    if mandatory_gates:
        env["OPENCODE_AUTOPILOT_MANDATORY_GATES"] = ",".join(mandatory_gates)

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
                _touch_stop(repo_root)
            time.sleep(max(1, int(poll_sec)))
    finally:
        _clear_stop(repo_root)


def _split_csv(value: Optional[str]) -> Optional[list[str]]:
    if value is None:
        return None
    v = str(value).strip()
    if not v:
        return []
    return [p.strip() for p in v.split(",") if p.strip()]


def _http_headers(token: Optional[str]) -> dict[str, str]:
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


def _http_get_json(
    url: str, *, token: Optional[str], timeout_sec: int = 10
) -> dict[str, Any]:
    req = Request(url, method="GET", headers=_http_headers(token))
    with urlopen(req, timeout=int(timeout_sec)) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    return data


def _http_post_json(
    url: str,
    *,
    token: Optional[str],
    payload: dict[str, Any],
    timeout_sec: int = 30,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", **_http_headers(token)}
    req = Request(url, method="POST", headers=headers, data=body)
    with urlopen(req, timeout=int(timeout_sec)) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    return data


def _local_agent_base_url(host: str, port: int) -> str:
    return f"http://{host}:{int(port)}"


def _ensure_inference_backend(
    *,
    base_url: str,
    token: Optional[str],
    roots: Optional[list[str]],
    extensions: Optional[list[str]],
    purpose: str,
    prefer: str,
    backend_type_override: Optional[str],
    max_size_gb: Optional[float],
    wait_ready_sec: int,
    force: bool,
) -> bool:
    # If already active and not forcing, do nothing.
    try:
        active = _http_get_json(
            base_url.rstrip("/") + "/inference/active",
            token=token,
            timeout_sec=10,
        )
        if not force and active.get("active_openai_base_url"):
            return True
    except Exception:
        return False

    payload: dict[str, Any] = {
        "purpose": str(purpose),
        "prefer": str(prefer),
        "apply": True,
        "rollbackOnFailure": True,
        "autoPort": True,
        "waitReadySec": int(wait_ready_sec),
        "setActiveChat": True,
        "setActiveEmbeddings": False,
    }
    if roots is not None:
        payload["roots"] = roots
    if extensions is not None:
        payload["extensions"] = extensions
    if backend_type_override:
        payload["backendTypeOverride"] = str(backend_type_override)
    if max_size_gb is not None:
        payload["maxSizeGb"] = float(max_size_gb)

    try:
        _http_post_json(
            base_url.rstrip("/") + "/inference/models/bootstrap",
            token=token,
            payload=payload,
            timeout_sec=max(30, int(wait_ready_sec) + 15),
        )
        return True
    except Exception:
        return False


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Claim a Guild task and run autopilot when the machine is idle."
    )
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--board", default="guild/ACTIVE_TASKS.md")
    parser.add_argument(
        "--actor", default=os.getenv("AAS_AUTOPILOT_ACTOR") or "Autopilot"
    )
    parser.add_argument(
        "--python",
        default=os.getenv("OPENCODE_AUTOPILOT_PYTHON")
        or os.getenv("PYTHON")
        or sys.executable,
    )
    parser.add_argument("--time-budget-min", type=int, default=60)
    parser.add_argument("--iterations", type=int, default=2)
    parser.add_argument("--idle-seconds", type=int, default=600)
    parser.add_argument("--poll-seconds", type=int, default=15)
    parser.add_argument("--max-cpu", type=float, default=70.0)
    parser.add_argument("--max-mem", type=float, default=85.0)

    parser.add_argument(
        "--use-local-agent-llm",
        action="store_true",
        default=False,
        help="Route autopilot LLM calls through Local Agent Host /v1 proxy.",
    )
    parser.add_argument(
        "--bootstrap-inference",
        action="store_true",
        default=False,
        help="Ensure a local inference backend is active via Local Agent Host.",
    )
    parser.add_argument(
        "--require-inference",
        action="store_true",
        default=False,
        help="If inference bootstrap fails, do not claim tasks or run autopilot.",
    )
    parser.add_argument(
        "--bootstrap-inference-force",
        action="store_true",
        default=False,
        help="Force inference bootstrap even if an active backend exists.",
    )
    parser.add_argument(
        "--local-agent-host",
        default=os.getenv("AAS_LOCAL_AGENT_HOST") or "127.0.0.1",
    )
    parser.add_argument(
        "--local-agent-port",
        type=int,
        default=int(os.getenv("AAS_LOCAL_AGENT_PORT") or "8031"),
    )
    parser.add_argument(
        "--bootstrap-roots",
        default=None,
        help="Comma-separated model roots to scan (must be allowed by AAS_LOCAL_AGENT_ROOTS in the host).",
    )
    parser.add_argument(
        "--bootstrap-extensions",
        default=".gguf",
        help="Comma-separated extensions (default: .gguf)",
    )
    parser.add_argument(
        "--bootstrap-purpose",
        default="chat",
        choices=["chat", "embeddings", "both"],
    )
    parser.add_argument(
        "--bootstrap-prefer",
        default="small",
        choices=["small", "quality"],
    )
    parser.add_argument("--bootstrap-max-size-gb", type=float, default=None)
    parser.add_argument(
        "--bootstrap-backend-type",
        default=None,
        help="Override backend type (stub|llama_cpp_python_server|llama_cpp_server)",
    )
    parser.add_argument("--bootstrap-wait-ready-sec", type=int, default=3)
    parser.add_argument(
        "--monitor-idle",
        action="store_true",
        default=True,
        help="While autopilot runs, stop it when user becomes active.",
    )
    parser.add_argument("--no-monitor-idle", dest="monitor_idle", action="store_false")
    parser.add_argument(
        "--once",
        action="store_true",
        default=False,
        help="Run a single idle-triggered cycle, then exit.",
    )
    parser.add_argument(
        "--batch-cycles",
        type=int,
        default=1,
        help="When --once is set, run up to N autopilot cycles before exiting (default: 1).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Bypass idle/CPU/memory gating (useful for testing).",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        default=False,
        help="Generate objective/state for a task without claiming or running autopilot.",
    )
    parser.add_argument(
        "--task-id",
        default=None,
        help="If set, claim this task id instead of selecting the next.",
    )
    parser.add_argument(
        "--branch-prefix",
        default="autopilot/",
        help="Prefix for the task branch name.",
    )
    parser.add_argument(
        "--base-ref",
        default=None,
        help="Git ref to base new task branches on (default: master/main if present).",
    )
    parser.add_argument(
        "--slot",
        type=int,
        default=1,
        help="Scheduler slot id (use multiple slots for parallel worktrees).",
    )
    parser.add_argument(
        "--slot-status",
        action="store_true",
        default=False,
        help="Print current slot state and exit.",
    )
    parser.add_argument(
        "--reset-slot",
        action="store_true",
        default=False,
        help="Clear the slot state file (does not modify the board).",
    )
    parser.add_argument(
        "--use-worktree",
        action="store_true",
        default=True,
        help="Run autopilot in a separate git worktree (recommended).",
    )
    parser.add_argument(
        "--no-worktree",
        dest="use_worktree",
        action="store_false",
        help="Run autopilot in the current worktree (unsafe if board edits are tracked).",
    )
    parser.add_argument(
        "--worktree-root",
        default=None,
        help="Worktree path (default: worktrees/autopilot-slot-<slot>).",
    )
    parser.add_argument(
        "--allow-priorities",
        default="medium,low",
        help="Comma-separated priorities eligible for unattended claiming (default: medium,low).",
    )
    parser.add_argument(
        "--allow-assigned",
        action="store_true",
        default=False,
        help="Allow claiming tasks already assigned to someone else.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Select/print a task but do not claim or run autopilot.",
    )
    parser.add_argument(
        "--claim-only",
        action="store_true",
        default=False,
        help="Claim a task and prepare branch/worktree/objective/state, but do not run autopilot.",
    )
    parser.add_argument(
        "--publish-outcome-nats",
        action="store_true",
        default=True,
        help="Publish emitted outcome records to NATS topic aas.orchestration.records.outcome.v1.",
    )
    parser.add_argument(
        "--no-publish-outcome-nats",
        dest="publish_outcome_nats",
        action="store_false",
        help="Disable NATS publication for outcome records (local file emission remains enabled).",
    )
    parser.add_argument(
        "--nats-url",
        default=os.getenv("AAS_NATS_URL") or "nats://localhost:4222",
        help="NATS server URL for outcome record publication.",
    )

    # Pass-through env knobs
    parser.add_argument("--llm-base-url", default=None)
    parser.add_argument("--llm-token", default=None)
    parser.add_argument("--exec-mode", default=None)
    parser.add_argument("--exec-base-url", default=None)
    parser.add_argument("--exec-token", default=None)
    parser.add_argument("--model", default=None)

    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    board_path = str(args.board)

    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    if not (repo_root / "tools" / "opencode_autopilot" / "autopilot.py").exists():
        raise SystemExit("Missing tools/opencode_autopilot/autopilot.py")

    if not _is_windows():
        raise SystemExit("Idle detection is currently Windows-only in this script.")

    lock = _acquire_lock(repo_root, f"guild_idle_scheduler_slot_{int(args.slot)}")
    if lock is None:
        # Another scheduler instance is running.
        return 0

    try:
        batch_remaining = max(1, int(args.batch_cycles))

        if bool(args.reset_slot):
            _clear_slot_state(repo_root, int(args.slot))
            print(f"Cleared slot state: {_slot_state_path(repo_root, int(args.slot))}")
            return 0

        if bool(args.slot_status):
            state = _load_slot_state(repo_root, int(args.slot))
            if not state:
                print(f"Slot {int(args.slot)}: (empty)")
            else:
                print(json.dumps(state, indent=2))
            return 0

        _write_heartbeat(
            repo_root,
            int(args.slot),
            "scheduler_started",
            detail="idle loop active",
        )

        allowed_priorities = {
            p.strip().lower()
            for p in str(args.allow_priorities).split(",")
            if p.strip()
        }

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
        if args.model:
            env_overrides["OPENCODE_AUTOPILOT_MODEL"] = str(args.model)

        if bool(args.use_local_agent_llm) and not args.llm_base_url:
            base = _local_agent_base_url(
                str(args.local_agent_host), int(args.local_agent_port)
            )
            env_overrides["OPENCODE_AUTOPILOT_BASE_URL"] = base
            env_overrides["AAS_LOCAL_AGENT_HOST"] = str(args.local_agent_host)
            env_overrides["AAS_LOCAL_AGENT_PORT"] = str(int(args.local_agent_port))
            # Autopilot requires a token value even if the local agent host does not.
            # Prefer AAS_LOCAL_AGENT_TOKEN; otherwise provide a placeholder.
            if not os.getenv("AAS_LOCAL_AGENT_TOKEN") and not args.llm_token:
                env_overrides.setdefault("OPENCODE_AUTOPILOT_API_KEY", "local")

        from core.guild_manager import GuildManager

        gm = GuildManager(task_board_path=board_path, artifact_dir="artifacts/guild")

        if bool(args.preview):
            _, tasks, status_map = gm.parse_board()
            selected: Optional[dict[str, Any]] = None
            if args.task_id:
                selected = next((t for t in tasks if t.get("id") == args.task_id), None)
            else:
                selected = _select_next_task(
                    tasks=tasks,
                    status_map=status_map,
                    actor_name=str(args.actor),
                    allowed_priorities=allowed_priorities,
                    require_unassigned=not bool(args.allow_assigned),
                )
            if not selected:
                print("No eligible task to preview")
                return 0

            task_id = str(selected.get("id") or "").strip()
            title = str(selected.get("title") or "").strip()
            sources_raw = str(
                selected.get("sources") or selected.get("execution_mode") or ""
            ).strip()
            if not task_id:
                print("No task id available to preview")
                return 0

            objective_file, state_file = _ensure_task_files(
                run_root=repo_root,
                artifact_root=repo_root,
                task_id=task_id,
                title=title,
                sources_raw=sources_raw,
                time_budget_minutes=int(args.time_budget_min),
                max_iterations=int(args.iterations),
            )
            print(f"Preview task: {task_id} - {title}")
            print(f"Objective: {objective_file}")
            print(f"State: {state_file}")
            print(
                'Run: ".venv/Scripts/python" tools/opencode_autopilot/autopilot.py --state '
                + state_file
                + " --time-budget-min "
                + str(int(args.time_budget_min))
            )
            return 0

        while True:
            idle = get_idle_seconds()
            cpu, mem = get_resource_snapshot()
            can_run_idle = idle is not None and idle >= float(args.idle_seconds)
            can_run_cpu = cpu is None or cpu <= float(args.max_cpu)
            can_run_mem = mem is None or mem <= float(args.max_mem)

            _write_heartbeat(
                repo_root,
                int(args.slot),
                "waiting",
                detail=(
                    f"idle={idle}, cpu={cpu}, mem={mem}, "
                    f"can_run_idle={can_run_idle}, can_run_cpu={can_run_cpu}, can_run_mem={can_run_mem}"
                ),
            )

            if bool(args.force):
                can_run_idle = True
                can_run_cpu = True
                can_run_mem = True

            if can_run_idle and can_run_cpu and can_run_mem:
                if bool(args.bootstrap_inference):
                    la_token = os.getenv("AAS_LOCAL_AGENT_TOKEN")
                    la_base = _local_agent_base_url(
                        str(args.local_agent_host), int(args.local_agent_port)
                    )
                    roots = _split_csv(args.bootstrap_roots)
                    exts = _split_csv(args.bootstrap_extensions)
                    ok = _ensure_inference_backend(
                        base_url=la_base,
                        token=la_token,
                        roots=roots,
                        extensions=exts,
                        purpose=str(args.bootstrap_purpose),
                        prefer=str(args.bootstrap_prefer),
                        backend_type_override=(
                            str(args.bootstrap_backend_type).strip()
                            if args.bootstrap_backend_type
                            else None
                        ),
                        max_size_gb=(
                            float(args.bootstrap_max_size_gb)
                            if args.bootstrap_max_size_gb is not None
                            else None
                        ),
                        wait_ready_sec=int(args.bootstrap_wait_ready_sec),
                        force=bool(args.bootstrap_inference_force),
                    )
                    if not ok and bool(args.require_inference):
                        if args.once:
                            return 2
                        time.sleep(max(5, int(args.poll_seconds)))
                        continue

                # If this slot already owns a task, resume it instead of claiming
                # additional in-progress work.
                slot_state = _load_slot_state(repo_root, int(args.slot))
                owned_task_id = str(slot_state.get("task_id") or "").strip()
                owned_title = str(slot_state.get("title") or "").strip()
                owned_branch = str(slot_state.get("branch") or "").strip()
                owned_worktree = str(slot_state.get("worktree") or "").strip()
                owned_state_file = str(slot_state.get("state_file") or "").strip()
                owned_sources_raw = str(slot_state.get("sources_raw") or "").strip()

                if owned_task_id and owned_branch:
                    if args.task_id and str(args.task_id).strip() != owned_task_id:
                        msg = (
                            f"Slot {int(args.slot)} is busy with {owned_task_id}"
                            + (f" ({owned_title})" if owned_title else "")
                            + "; refusing to switch tasks."
                        )
                        if args.dry_run:
                            print(msg)
                            return 0
                        if args.once:
                            print(msg)
                            return 2
                        time.sleep(max(5, int(args.poll_seconds)))
                        continue

                    if args.dry_run:
                        print(f"Would resume: {owned_task_id} - {owned_title}")
                        return 0

                    if _is_task_done(repo_root, owned_task_id):
                        done_lock = _acquire_lock(repo_root, "guild_claim")
                        try:
                            if done_lock is None:
                                # Another slot is updating the board; try again later.
                                pass
                            else:
                                gm.update_task_fields(
                                    owned_task_id,
                                    {"status": "Done", "assignee": str(args.actor)},
                                )
                        finally:
                            _release_lock(done_lock)
                        if done_lock is not None:
                            _clear_slot_state(repo_root, int(args.slot))
                        if args.once:
                            return 0
                        time.sleep(max(5, int(args.poll_seconds)))
                        continue

                    run_root = repo_root
                    if bool(args.use_worktree):
                        try:
                            run_root = _prepare_slot_worktree(
                                repo_root=repo_root,
                                slot=int(args.slot),
                                branch=owned_branch,
                                worktree_root=owned_worktree or args.worktree_root,
                            )
                        except Exception as exc:
                            _copy_pause_report(
                                run_root=repo_root,
                                artifact_root=repo_root,
                                task_id=owned_task_id,
                            )
                            try:
                                dest = (
                                    _task_artifact_dir(repo_root, owned_task_id)
                                    / "PAUSE_REPORT.md"
                                )
                                dest.parent.mkdir(parents=True, exist_ok=True)
                                existing = ""
                                if dest.exists():
                                    existing = dest.read_text(
                                        encoding="utf-8", errors="replace"
                                    )
                                dest.write_text(
                                    existing
                                    + "\n\nWORKTREE_ERROR:\n"
                                    + str(exc)
                                    + "\n",
                                    encoding="utf-8",
                                )
                            except Exception:
                                pass
                            if args.once:
                                return 2
                            time.sleep(max(5, int(args.poll_seconds)))
                            continue
                    else:
                        _run_git(repo_root, ["checkout", owned_branch], check=True)

                    if not _is_worktree_clean(run_root):
                        _copy_pause_report(
                            run_root=run_root,
                            artifact_root=repo_root,
                            task_id=owned_task_id,
                        )
                        if args.once:
                            return 2
                        time.sleep(max(5, int(args.poll_seconds)))
                        continue

                    # Ensure state exists (or recreate it) in the run worktree.
                    if not owned_state_file:
                        _, owned_state_file = _ensure_task_files(
                            run_root=run_root,
                            artifact_root=repo_root,
                            task_id=owned_task_id,
                            title=owned_title,
                            sources_raw=owned_sources_raw,
                            time_budget_minutes=int(args.time_budget_min),
                            max_iterations=int(args.iterations),
                        )
                        slot_state["state_file"] = owned_state_file
                        _save_slot_state(repo_root, int(args.slot), slot_state)

                    if bool(args.claim_only):
                        print(
                            "Prepared task "
                            + owned_task_id
                            + " on branch "
                            + owned_branch
                            + " in "
                            + str(run_root)
                        )
                        return 0

                    # Phase 1-3: Policy Orchestrator Decision
                    model_override, fallback_chain, mandatory_gates = _decide_policy(
                        repo_root, owned_task_id, owned_title
                    )

                    _write_heartbeat(
                        repo_root,
                        int(args.slot),
                        "autopilot_running",
                        task_id=owned_task_id,
                        branch=owned_branch,
                        detail=f"state={owned_state_file}",
                    )

                    try:
                        rc = _run_autopilot_once(
                            repo_root=run_root,
                            python_exe=str(args.python),
                            state=owned_state_file,
                            time_budget_min=int(args.time_budget_min),
                            iterations=int(args.iterations),
                            env_overrides=env_overrides,
                            monitor_idle=bool(args.monitor_idle),
                            idle_threshold_sec=int(args.idle_seconds),
                            poll_sec=int(args.poll_seconds),
                            model_override=model_override,
                            fallback_chain=fallback_chain,
                            mandatory_gates=mandatory_gates,
                        )
                    except Exception as exc:
                        _write_heartbeat(
                            repo_root,
                            int(args.slot),
                            "autopilot_exception",
                            task_id=owned_task_id,
                            branch=owned_branch,
                            detail=str(exc),
                        )
                        rc = 2

                    slot_state["last_rc"] = int(rc)
                    slot_state["last_run_ts"] = time.time()

                    done_now = _is_task_done(repo_root, owned_task_id)
                    outcome = _emit_outcome_record(
                        repo_root=repo_root,
                        slot_state=slot_state,
                        slot=int(args.slot),
                        task_id=owned_task_id,
                        actor=str(args.actor),
                        rc=int(rc),
                        done=bool(done_now),
                    )
                    published = _publish_outcome_record_nats(
                        repo_root=repo_root,
                        enabled=bool(args.publish_outcome_nats),
                        nats_url=str(args.nats_url),
                        record=outcome,
                    )
                    slot_state["last_outcome_id"] = str(outcome.get("outcome_id") or "")
                    slot_state["last_outcome_published"] = bool(published)
                    _save_slot_state(repo_root, int(args.slot), slot_state)

                    if int(rc) != 0:
                        _write_heartbeat(
                            repo_root,
                            int(args.slot),
                            "autopilot_paused",
                            task_id=owned_task_id,
                            branch=owned_branch,
                            detail=f"exit_code={int(rc)}",
                        )
                        _copy_pause_report(
                            run_root=run_root,
                            artifact_root=repo_root,
                            task_id=owned_task_id,
                        )
                    else:
                        _write_heartbeat(
                            repo_root,
                            int(args.slot),
                            "autopilot_completed_cycle",
                            task_id=owned_task_id,
                            branch=owned_branch,
                            detail="cycle completed",
                        )
                        if done_now:
                            done_lock = _acquire_lock(repo_root, "guild_claim")
                            try:
                                if done_lock is None:
                                    pass
                                else:
                                    gm.update_task_fields(
                                        owned_task_id,
                                        {"status": "Done", "assignee": str(args.actor)},
                                    )
                            finally:
                                _release_lock(done_lock)
                            if done_lock is not None:
                                _clear_slot_state(repo_root, int(args.slot))

                    if args.once:
                        batch_remaining -= 1
                        if batch_remaining <= 0:
                            return int(rc)

                    time.sleep(max(5, int(args.poll_seconds)))
                    continue

                claim_lock = _acquire_lock(repo_root, "guild_claim")
                if claim_lock is None:
                    time.sleep(max(5, int(args.poll_seconds)))
                    continue

                selected: Optional[dict[str, Any]] = None
                task_id = ""
                title = ""
                branch = ""
                sources_raw = ""
                try:
                    _, tasks, status_map = gm.parse_board()
                    if args.task_id:
                        selected = next(
                            (t for t in tasks if t.get("id") == args.task_id), None
                        )
                    else:
                        selected = _select_next_task(
                            tasks=tasks,
                            status_map=status_map,
                            actor_name=str(args.actor),
                            allowed_priorities=allowed_priorities,
                            require_unassigned=not bool(args.allow_assigned),
                        )

                    if not selected:
                        if args.once:
                            return 0
                        time.sleep(max(5, int(args.poll_seconds)))
                        continue

                    task_id = str(selected.get("id") or "").strip()
                    title = str(selected.get("title") or "").strip()
                    sources_raw = str(
                        selected.get("sources") or selected.get("execution_mode") or ""
                    ).strip()
                    if not task_id:
                        if args.once:
                            return 0
                        time.sleep(max(5, int(args.poll_seconds)))
                        continue

                    branch = str(args.branch_prefix) + _safe_branch_name(task_id)

                    if args.dry_run:
                        print(f"Would claim: {task_id} - {title}")
                        return 0

                    ok = _claim_task_markdown(
                        repo_root,
                        board_path=board_path,
                        task_id=task_id,
                        actor_name=str(args.actor),
                    )
                    if not ok:
                        if args.once:
                            return 0
                        time.sleep(max(5, int(args.poll_seconds)))
                        continue
                finally:
                    _release_lock(claim_lock)

                base_ref = str(args.base_ref).strip() if args.base_ref else ""
                if not base_ref:
                    base_ref = _default_base_ref(repo_root)
                _ensure_branch(repo_root, branch=branch, base_ref=base_ref)

                run_root = repo_root
                if bool(args.use_worktree):
                    try:
                        run_root = _prepare_slot_worktree(
                            repo_root=repo_root,
                            slot=int(args.slot),
                            branch=branch,
                            worktree_root=args.worktree_root,
                        )
                    except Exception as exc:
                        _copy_pause_report(
                            run_root=repo_root,
                            artifact_root=repo_root,
                            task_id=task_id,
                        )
                        # Append the specific worktree error into the pause report.
                        try:
                            dest = (
                                _task_artifact_dir(repo_root, task_id)
                                / "PAUSE_REPORT.md"
                            )
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            existing = ""
                            if dest.exists():
                                existing = dest.read_text(
                                    encoding="utf-8", errors="replace"
                                )
                            dest.write_text(
                                (existing + "\n\nWORKTREE_ERROR:\n" + str(exc) + "\n"),
                                encoding="utf-8",
                            )
                        except Exception:
                            pass
                        if args.once:
                            return 2
                        time.sleep(max(5, int(args.poll_seconds)))
                        continue
                else:
                    _run_git(repo_root, ["checkout", branch], check=True)

                # Autopilot requires a clean worktree at iteration start.
                if not _is_worktree_clean(run_root):
                    _copy_pause_report(
                        run_root=run_root,
                        artifact_root=repo_root,
                        task_id=task_id,
                    )
                    if args.once:
                        return 2
                    time.sleep(max(5, int(args.poll_seconds)))
                    continue

                objective_file, state_file = _ensure_task_files(
                    run_root=run_root,
                    artifact_root=repo_root,
                    task_id=task_id,
                    title=title,
                    sources_raw=sources_raw,
                    time_budget_minutes=int(args.time_budget_min),
                    max_iterations=int(args.iterations),
                )

                # Slot ownership: persist so we resume instead of claiming more.
                _save_slot_state(
                    repo_root,
                    int(args.slot),
                    {
                        "task_id": task_id,
                        "work_packet_id": _new_id("wpk"),
                        "title": title,
                        "branch": branch,
                        "worktree": str(run_root) if bool(args.use_worktree) else "",
                        "sources_raw": sources_raw,
                        "objective_file": objective_file,
                        "state_file": state_file,
                        "claimed_ts": time.time(),
                        "slot": int(args.slot),
                    },
                )

                if bool(args.claim_only):
                    print(
                        "Prepared task "
                        + task_id
                        + " on branch "
                        + branch
                        + " in "
                        + str(run_root)
                    )
                    return 0

                _write_heartbeat(
                    repo_root,
                    int(args.slot),
                    "autopilot_running",
                    task_id=task_id,
                    branch=branch,
                    detail=f"state={state_file}",
                )

                try:
                    rc = _run_autopilot_once(
                        repo_root=run_root,
                        python_exe=str(args.python),
                        state=state_file,
                        time_budget_min=int(args.time_budget_min),
                        iterations=int(args.iterations),
                        env_overrides=env_overrides,
                        monitor_idle=bool(args.monitor_idle),
                        idle_threshold_sec=int(args.idle_seconds),
                        poll_sec=int(args.poll_seconds),
                    )
                except Exception as exc:
                    _write_heartbeat(
                        repo_root,
                        int(args.slot),
                        "autopilot_exception",
                        task_id=task_id,
                        branch=branch,
                        detail=str(exc),
                    )
                    rc = 2

                # Emit canonical runtime outcome record for each cycle.
                slot_state_after = _load_slot_state(repo_root, int(args.slot))
                done_now = _is_task_done(repo_root, task_id)
                outcome = _emit_outcome_record(
                    repo_root=repo_root,
                    slot_state=slot_state_after,
                    slot=int(args.slot),
                    task_id=task_id,
                    actor=str(args.actor),
                    rc=int(rc),
                    done=bool(done_now),
                )
                published = _publish_outcome_record_nats(
                    repo_root=repo_root,
                    enabled=bool(args.publish_outcome_nats),
                    nats_url=str(args.nats_url),
                    record=outcome,
                )
                slot_state_after["last_rc"] = int(rc)
                slot_state_after["last_run_ts"] = time.time()
                slot_state_after["last_outcome_id"] = str(outcome.get("outcome_id") or "")
                slot_state_after["last_outcome_published"] = bool(published)
                _save_slot_state(repo_root, int(args.slot), slot_state_after)

                if int(rc) != 0:
                    _write_heartbeat(
                        repo_root,
                        int(args.slot),
                        "autopilot_paused",
                        task_id=task_id,
                        branch=branch,
                        detail=f"exit_code={int(rc)}",
                    )
                    _copy_pause_report(
                        run_root=run_root,
                        artifact_root=repo_root,
                        task_id=task_id,
                    )
                else:
                    _write_heartbeat(
                        repo_root,
                        int(args.slot),
                        "autopilot_completed_cycle",
                        task_id=task_id,
                        branch=branch,
                        detail="cycle completed",
                    )
                    if done_now:
                        done_lock = _acquire_lock(repo_root, "guild_claim")
                        try:
                            if done_lock is None:
                                # Another slot is updating the board; keep slot state
                                # so we can retry on the next cycle.
                                pass
                            else:
                                gm.update_task_fields(
                                    task_id,
                                    {"status": "Done", "assignee": str(args.actor)},
                                )
                        finally:
                            _release_lock(done_lock)
                        if done_lock is not None:
                            _clear_slot_state(repo_root, int(args.slot))

                if args.once:
                    batch_remaining -= 1
                    if batch_remaining <= 0:
                        return int(rc)

                # Backoff between cycles.
                time.sleep(max(5, int(args.poll_seconds)))
            else:
                if args.once:
                    return 0
                time.sleep(max(5, int(args.poll_seconds)))
    finally:
        _release_lock(lock)


if __name__ == "__main__":
    raise SystemExit(main())
