from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
import time
from urllib.parse import urlparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_DEFAULT_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_DEFAULT_REPO_ROOT))

import httpx

from uaf.orchestrator_telemetry import get_orchestrator_telemetry


DEFAULT_SYSTEM = """You are OpenCode Autopilot.

You operate in small, safe batches and output EXACTLY:

1) A single-line commit message.
2) A unified diff patch in a fenced code block with info string 'diff'.

Rules:
- Keep changes minimal and focused.
- Preserve stable public APIs described in the objective.
- Do NOT add secrets or modify .env files.
- If blocked, output a commit message 'PAUSE' and a diff that writes `.opencode/PAUSED.md` explaining the blocker.
"""


REVIEW_SYSTEM = """You are OpenCode Autopilot Drift Reviewer.

Given the objective and the proposed commit+patch, decide if it is aligned.

Output exactly one word on the first line: PASS or PAUSE.
If PAUSE, provide 3-8 lines explaining the drift/blocker.
"""


@dataclass
class State:
    objective_file: str
    allow_paths: List[str]
    deny_globs: List[str]
    branch_mode: str
    max_files_changed: int
    max_net_lines: int
    acceptance_gate: List[str]
    model: str
    max_iterations: int
    time_budget_minutes: int
    last_checkpoint: Dict[str, Any]


class ExecBackend:
    def run(self, command: str, *, timeout_sec: int = 120) -> Tuple[int, str, str]:
        raise NotImplementedError

    def read_text(self, path: str) -> str:
        raise NotImplementedError

    def write_text(self, path: str, content: str, *, overwrite: bool = True) -> None:
        raise NotImplementedError

    def exists(self, path: str) -> bool:
        raise NotImplementedError


class LocalBackend(ExecBackend):
    def run(self, command: str, *, timeout_sec: int = 120) -> Tuple[int, str, str]:
        p = _run(command, check=False, timeout_sec=timeout_sec)
        return p.returncode, p.stdout or "", p.stderr or ""

    def read_text(self, path: str) -> str:
        return Path(path).read_text(encoding="utf-8")

    def write_text(self, path: str, content: str, *, overwrite: bool = True) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists() and not overwrite:
            raise FileExistsError(path)
        p.write_text(content, encoding="utf-8")

    def exists(self, path: str) -> bool:
        return Path(path).exists()


class LocalAgentBackend(ExecBackend):
    def __init__(self, *, base_url: str, token: Optional[str]):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _headers(self) -> Dict[str, str]:
        if not self.token:
            return {}
        return {"Authorization": f"Bearer {self.token}"}

    def _post_json(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = self.base_url + path
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(url, json=payload, headers=self._headers())
            resp.raise_for_status()
            return resp.json()

    def _get_json(self, path: str) -> Dict[str, Any]:
        url = self.base_url + path
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(url, headers=self._headers())
            resp.raise_for_status()
            return resp.json()

    def run(self, command: str, *, timeout_sec: int = 120) -> Tuple[int, str, str]:
        data = self._post_json(
            "/tool",
            {"command": command, "timeout_sec": int(timeout_sec)},
        )
        return (
            int(data.get("exit_code") or 0),
            str(data.get("stdout") or ""),
            str(data.get("stderr") or ""),
        )

    def read_text(self, path: str) -> str:
        data = self._post_json("/fs/read", {"path": path, "encoding": "utf-8"})
        content = data.get("content")
        if content is None:
            raise FileNotFoundError(path)
        return str(content)

    def write_text(self, path: str, content: str, *, overwrite: bool = True) -> None:
        self._post_json(
            "/fs/write",
            {
                "path": path,
                "content": content,
                "encoding": "utf-8",
                "overwrite": bool(overwrite),
            },
        )

    def exists(self, path: str) -> bool:
        try:
            _ = self._post_json("/fs/stat", {"path": path})
            return True
        except httpx.HTTPStatusError as exc:
            if exc.response is not None and exc.response.status_code == 404:
                return False
            raise


def _resolve_exec_backend() -> ExecBackend:
    """Select an execution backend.

    Modes:
    - local (default): run commands on this machine
    - local_agent: run commands via Local Agent Host (/tool, /fs/*)
    """

    mode = (os.getenv("OPENCODE_AUTOPILOT_EXEC_MODE") or "local").strip().lower()
    if mode in {"local", "subprocess"}:
        return LocalBackend()

    if mode in {"local_agent", "local-agent", "agent", "host"}:
        base_url = (
            os.getenv("OPENCODE_AUTOPILOT_EXEC_BASE_URL")
            or os.getenv("OPENCODE_AUTOPILOT_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or "http://127.0.0.1:8031"
        )
        token = os.getenv("OPENCODE_AUTOPILOT_EXEC_TOKEN") or os.getenv(
            "AAS_LOCAL_AGENT_TOKEN"
        )
        return LocalAgentBackend(base_url=base_url, token=token)

    raise SystemExit(f"Unknown OPENCODE_AUTOPILOT_EXEC_MODE: {mode}")


def _run(
    cmd: str, *, check: bool = True, timeout_sec: Optional[int] = None
) -> subprocess.CompletedProcess:
    shell_meta = {"|", "&", ">", "<"}
    use_shell = any(ch in cmd for ch in shell_meta)
    if use_shell:
        return subprocess.run(
            cmd,
            shell=True,
            text=True,
            capture_output=True,
            check=check,
            timeout=timeout_sec,
        )

    args = shlex.split(cmd, posix=(os.name != "nt"))
    return subprocess.run(
        args,
        shell=False,
        text=True,
        capture_output=True,
        check=check,
        timeout=timeout_sec,
    )


def _git(cmd: str, *, check: bool = True) -> str:
    # Avoid `shell=True` for git commands.
    tokens = shlex.split(cmd, posix=(os.name != "nt"))

    import shutil

    git_exe = shutil.which("git")
    if not git_exe and os.name == "nt":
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
                git_exe = c
                break

    if not git_exe:
        git_exe = "git"

    return subprocess.run(
        [git_exe, *tokens],
        shell=False,
        text=True,
        capture_output=True,
        check=check,
    ).stdout


def _repo_root() -> Path:
    out = _git("rev-parse --show-toplevel").strip()
    return Path(out)


def _now_utc_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _maybe_load_dotenv() -> None:
    """Load OPENAI_API_KEY from repo-local .env if not in process env.

    This keeps secrets out of git while enabling unattended runs.
    """

    root = _repo_root()
    for name in (".env", ".env.local"):
        path = root / name
        if not path.exists() or not path.is_file():
            continue
        try:
            for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.lower().startswith("export "):
                    line = line[7:].strip()
                if "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip("\"'")
                if not key:
                    continue
                # Do not overwrite process-provided env vars.
                os.environ.setdefault(key, val)
        except Exception:
            continue


def _openai_base_url() -> str:
    """Resolve a base URL for the Responses API.

    Supports both `https://api.openai.com` and `https://api.openai.com/v1` style.
    """

    return (
        os.getenv("OPENCODE_AUTOPILOT_BASE_URL")
        or os.getenv("OPENAI_BASE_URL")
        or "https://api.openai.com"
    )


def _looks_like_local_agent_host(base_url: str) -> bool:
    try:
        parsed = urlparse(base_url)
    except Exception:
        return False
    host = (parsed.hostname or "").lower()
    if host not in {"127.0.0.1", "localhost"}:
        return False
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        expected = int(os.getenv("AAS_LOCAL_AGENT_PORT", "8031"))
    except ValueError:
        expected = 8031
    return port == expected


def _openai_api_key(base_url: str) -> str:
    """Resolve an API key/token.

    Precedence:
    1) OPENCODE_AUTOPILOT_API_KEY
    2) If base_url looks like Local Agent Host: AAS_LOCAL_AGENT_TOKEN
    3) OPENAI_API_KEY
    """

    explicit = os.getenv("OPENCODE_AUTOPILOT_API_KEY") or os.getenv(
        "OPENCODE_AUTOPILOT_LLM_TOKEN"
    )
    if explicit:
        return explicit

    # Prefer Local Agent Host token when hitting a non-OpenAI host.
    host = (urlparse(base_url).hostname or "").lower()
    if host and host not in {"api.openai.com"}:
        token = os.getenv("AAS_LOCAL_AGENT_TOKEN")
        if token:
            return token
    key = os.getenv("OPENAI_API_KEY")
    if key:
        return key
    raise SystemExit(
        "No API key found (set OPENCODE_AUTOPILOT_API_KEY or OPENAI_API_KEY)"
    )


def _responses_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    # Local connections (LM Studio/Ollama) usually don't support AAS /responses
    if "127.0.0.1" in base or "localhost" in base:
        if base.endswith("/v1"):
             return base + "/chat/completions"
        return base + "/v1/chat/completions"

    if base.endswith("/v1"):
        return base + "/responses"
    return base + "/v1/responses"


def _load_state_template(path: Path) -> State:
    raw = json.loads(_read_text(path))
    
    # Load acceptance gates from state file
    acceptance_gate = list(raw.get("acceptance_gate") or [])
    
    # Phase 3: Prepend mandatory gates from policy orchestrator (env var)
    mandatory_gates_env = os.getenv("OPENCODE_AUTOPILOT_MANDATORY_GATES")
    if mandatory_gates_env:
        mandatory_gates = [g.strip() for g in mandatory_gates_env.split(",") if g.strip()]
        # Prepend mandatory gates (cannot be overridden by user)
        acceptance_gate = mandatory_gates + acceptance_gate
    
    return State(
        objective_file=raw["objective_file"],
        allow_paths=list(raw.get("allow_paths") or []),
        deny_globs=list(raw.get("deny_globs") or []),
        branch_mode=str(raw.get("branch_mode") or "branch-only"),
        max_files_changed=int(raw.get("max_files_changed") or 10),
        max_net_lines=int(raw.get("max_net_lines") or 400),
        acceptance_gate=acceptance_gate,
        model=str(raw.get("model") or "gpt-5.3-codex"),
        max_iterations=int(raw.get("max_iterations") or 9999),
        time_budget_minutes=int(raw.get("time_budget_minutes") or 60),
        last_checkpoint=dict(raw.get("last_checkpoint") or {}),
    )


def _is_denied(rel: str, deny_globs: List[str]) -> bool:
    rel = rel.replace("\\", "/")
    for pat in deny_globs:
        if fnmatch.fnmatch(rel, pat):
            return True
    return False


def _is_allowed(rel: str, allow_paths: List[str]) -> bool:
    rel = rel.replace("\\", "/")
    if not allow_paths:
        return True
    return any(
        rel.startswith(prefix.rstrip("/") + "/") or rel == prefix.rstrip("/")
        for prefix in allow_paths
    )


def _current_branch() -> str:
    return _git("branch --show-current").strip()


def _ensure_not_on_master() -> None:
    branch = _current_branch()
    if branch in {"master", "main"}:
        raise SystemExit(f"Refusing to run on protected branch: {branch}")


def _repo_snapshot() -> Dict[str, str]:
    return {
        "branch": _current_branch(),
        "status": _git("status --porcelain=v1"),
        "diff": _git("diff"),
        "staged": _git("diff --staged"),
        "log": _git("log -20 --oneline --decorate"),
    }


def _backend_git(backend: ExecBackend, cmd: str) -> str:
    code, out, err = backend.run(f"git {cmd}", timeout_sec=120)
    if code != 0:
        raise RuntimeError(f"git {cmd} failed\n{err}\n{out}")
    return out


def _backend_snapshot(backend: ExecBackend) -> Dict[str, str]:
    branch = _backend_git(backend, "branch --show-current").strip()
    return {
        "branch": branch,
        "status": _backend_git(backend, "status --porcelain=v1"),
        "diff": _backend_git(backend, "diff"),
        "staged": _backend_git(backend, "diff --staged"),
        "log": _backend_git(backend, "log -20 --oneline --decorate"),
    }


def _backend_changed_files(backend: ExecBackend) -> List[str]:
    out = _backend_git(backend, "status --porcelain=v1")
    files: List[str] = []
    for line in out.splitlines():
        if not line:
            continue
        path_part = line[3:].strip()
        if not path_part:
            continue
        if "->" in path_part:
            path_part = path_part.split("->", 1)[1].strip()
        files.append(path_part)
    return files


def _backend_numstat(backend: ExecBackend) -> List[Tuple[int, int, str]]:
    out = _backend_git(backend, "diff --numstat")
    rows: List[Tuple[int, int, str]] = []
    for line in out.splitlines():
        try:
            a, d, p = line.split("\t", 2)
        except ValueError:
            continue
        if a == "-" or d == "-":
            continue
        try:
            rows.append((int(a), int(d), p))
        except ValueError:
            continue
    return rows


def _changed_files() -> List[str]:
    out = _git("status --porcelain=v1")
    files: List[str] = []
    for line in out.splitlines():
        if not line:
            continue
        # format: XY <path>
        path_part = line[3:].strip()
        if not path_part:
            continue
        # Handle renames: "old -> new"
        if "->" in path_part:
            path_part = path_part.split("->", 1)[1].strip()
        files.append(path_part)
    return files


def _numstat() -> List[Tuple[int, int, str]]:
    out = _git("diff --numstat")
    rows: List[Tuple[int, int, str]] = []
    for line in out.splitlines():
        try:
            a, d, p = line.split("\t", 2)
        except ValueError:
            continue
        if a == "-" or d == "-":
            # binary
            continue
        try:
            rows.append((int(a), int(d), p))
        except ValueError:
            continue
    return rows


def _net_lines(numstat: List[Tuple[int, int, str]]) -> int:
    return sum(abs(a - d) for a, d, _ in numstat)


def _call_openai(*, model: str, system: str, user: str) -> str:
    _maybe_load_dotenv()
    base_url = _openai_base_url()
    api_key = _openai_api_key(base_url)
    url = _responses_url(base_url)

    is_chat_completions = "/chat/completions" in url

    if is_chat_completions:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": 3000,
            "temperature": 0.2,
        }
    else:
        payload = {
            "model": model,
            "input": [
                {
                    "role": "system",
                    "content": [{"type": "text", "text": system}],
                },
                {
                    "role": "user",
                    "content": [{"type": "text", "text": user}],
                },
            ],
            "max_output_tokens": 3000,
        }

    headers = {"Authorization": f"Bearer {api_key}"}
    with httpx.Client(timeout=120.0) as client:
        resp = client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    if is_chat_completions:
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            raise RuntimeError(f"Unexpected OpenAI response format: {data}")

    # Extract text from Responses API output.
    text_parts: List[str] = []
    for item in data.get("output", []) or []:
        for c in item.get("content", []) or []:
            # Handle both observed 'output_text' and standard 'text' types
            if c.get("type") in {"output_text", "text"}:
                text_parts.append(c.get("text", ""))
    return "\n".join(text_parts).strip()


def _parse_model_output(text: str) -> Tuple[str, str]:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise ValueError("Empty model output")

    commit_msg = lines[0].strip()
    m = re.search(r"```diff\s*(.*?)\s*```", text, re.DOTALL)
    if not m:
        raise ValueError("Missing ```diff fenced block")
    patch = m.group(1)
    return commit_msg, patch


def _extract_task_id_from_objective(objective: str) -> str:
    """Extract task id from objective heading when available."""
    first_line = (objective.splitlines() or [""])[0].strip()
    prefix = "# Task Objective:"
    if first_line.startswith(prefix):
        return first_line[len(prefix) :].strip() or "unknown"
    return "unknown"


def _review_patch(
    *, model: str, objective: str, commit_msg: str, patch: str
) -> Tuple[bool, str]:
    prompt = (
        "Objective:\n"
        + objective.strip()
        + "\n\nProposed commit:\n"
        + commit_msg.strip()
        + "\n\nProposed patch (unified diff):\n\n"
        + patch.strip()
        + "\n"
    )
    out = _call_openai(model=model, system=REVIEW_SYSTEM, user=prompt)
    first = (out.splitlines()[0].strip() if out else "").upper()
    return first == "PASS", out


def _apply_patch(patch: str) -> None:
    tmp = Path(".opencode") / "_autopilot.patch"
    _write_text(tmp, patch)
    try:
        _run(f"git apply --whitespace=fix --reject --verbose {tmp.as_posix()}")
    finally:
        with contextlib_suppress():
            tmp.unlink()


def _apply_patch_backend(backend: ExecBackend, patch: str) -> None:
    backend.write_text(".opencode/_autopilot.patch", patch, overwrite=True)
    code, out, err = backend.run(
        "git apply --whitespace=fix --reject --verbose .opencode/_autopilot.patch",
        timeout_sec=120,
    )
    if code != 0:
        raise RuntimeError(f"git apply failed\n{err}\n{out}")


def contextlib_suppress():
    import contextlib

    return contextlib.suppress(Exception)


def _run_gate(cmds: List[str]) -> None:
    for cmd in cmds:
        p = _run(cmd, check=False)
        if p.returncode != 0:
            raise RuntimeError(
                f"Gate failed: {cmd}\nstdout:\n{p.stdout}\nstderr:\n{p.stderr}"
            )


def _run_gate_backend(
    backend: ExecBackend,
    cmds: List[str],
    *,
    task_id: str = "unknown",
) -> None:
    telemetry = get_orchestrator_telemetry()
    for cmd in cmds:
        started = time.perf_counter()
        code, out, err = backend.run(cmd, timeout_sec=180)
        duration_ms = int((time.perf_counter() - started) * 1000)
        if code != 0:
            telemetry.emit_gate_result(
                task_id=task_id,
                gate_name=cmd,
                passed=False,
                duration_ms=duration_ms,
                failure_reason=(err or out or "gate_failed")[:500],
            )
            raise RuntimeError(f"Gate failed: {cmd}\nstdout:\n{out}\nstderr:\n{err}")
        telemetry.emit_gate_result(
            task_id=task_id,
            gate_name=cmd,
            passed=True,
            duration_ms=duration_ms,
            failure_reason=None,
        )


def _stage_and_commit(commit_msg: str, deny_globs: List[str]) -> str:
    _run("git add -A")
    staged = _git("diff --staged --name-only").splitlines()
    for p in staged:
        if _is_denied(p, deny_globs):
            raise RuntimeError(f"Refusing to commit denied path: {p}")

    if not staged:
        raise RuntimeError("No staged changes to commit")

    _run(f"git commit -m {json.dumps(commit_msg)}")
    sha = _git("rev-parse HEAD").strip()
    return sha


def _push() -> None:
    _run("git push")


def _write_checkpoint(
    state_path: Path, state: State, *, commit: Optional[str], summary: str
) -> None:
    payload = {
        "objective_file": state.objective_file,
        "allow_paths": state.allow_paths,
        "deny_globs": state.deny_globs,
        "branch_mode": state.branch_mode,
        "max_files_changed": state.max_files_changed,
        "max_net_lines": state.max_net_lines,
        "acceptance_gate": state.acceptance_gate,
        "model": state.model,
        "max_iterations": state.max_iterations,
        "time_budget_minutes": state.time_budget_minutes,
        "last_checkpoint": {
            "ts_utc": _now_utc_iso(),
            "commit": commit,
            "summary": summary,
        },
    }
    _write_text(state_path, json.dumps(payload, indent=2) + "\n")


def _build_prompt(objective: str, snap: Dict[str, str]) -> str:
    # Keep prompt bounded; include core signals only.
    return (
        "Objective (read and follow):\n"
        + objective.strip()
        + "\n\n"
        + "Repo state:\n"
        + f"BRANCH: {snap['branch']}\n"
        + "GIT_STATUS:\n"
        + (snap["status"] or "(clean)")
        + "\n\nGIT_DIFF (unstaged):\n"
        + (snap["diff"][:12000] or "(none)")
        + "\n\nGIT_DIFF (staged):\n"
        + (snap["staged"][:12000] or "(none)")
        + "\n\nRECENT_LOG:\n"
        + (snap["log"] or "")
        + "\n\n"
        + "Task: Propose ONE small batch and output commit message + unified diff."
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", default=".opencode/autopilot_state.template.json")
    parser.add_argument("--time-budget-min", type=int, default=None)
    parser.add_argument("--iterations", type=int, default=None)
    args = parser.parse_args()

    root = _repo_root()
    os.chdir(root)

    backend = _resolve_exec_backend()

    # Branch safety check via backend.
    branch = _backend_git(backend, "branch --show-current").strip()
    if branch in {"master", "main"}:
        raise SystemExit(f"Refusing to run on protected branch: {branch}")

    template_path = Path(args.state)
    state = _load_state_template(template_path)
    if args.time_budget_min is not None:
        state.time_budget_minutes = int(args.time_budget_min)
    if args.iterations is not None:
        state.max_iterations = int(args.iterations)

    objective = (
        backend.read_text(state.objective_file)
        if backend.exists(state.objective_file)
        else ""
    )
    if not objective.strip():
        raise SystemExit(f"Objective file missing/empty: {state.objective_file}")
    task_id = _extract_task_id_from_objective(objective)

    run_state_path = Path(".opencode") / "autopilot_state.json"
    pause_path = Path(".opencode") / "PAUSED.md"
    stop_path = Path(".opencode") / "STOP"

    t0 = time.time()
    deadline = t0 + (state.time_budget_minutes * 60)
    iterations = 0

    while time.time() < deadline and iterations < state.max_iterations:
        iterations += 1

        # Refuse to proceed with a dirty worktree at the start of an iteration.
        # This prevents accidentally committing unrelated local edits.
        dirty = _backend_git(backend, "status --porcelain=v1").strip()
        if dirty:
            _write_text(
                pause_path,
                "PAUSED: worktree is not clean at iteration start\n\n" + dirty + "\n",
            )
            _write_checkpoint(run_state_path, state, commit=None, summary="Paused")
            return 2

        if backend.exists(str(stop_path)):
            _write_checkpoint(run_state_path, state, commit=None, summary="Stopped")
            return 0

        # Re-ground every loop.
        objective = backend.read_text(state.objective_file)
        snap = _backend_snapshot(backend)
        prompt = _build_prompt(objective, snap)

        # Phase 1: Model selection from policy orchestrator via env var
        # Precedence: OPENCODE_AUTOPILOT_MODEL_OVERRIDE > OPENCODE_AUTOPILOT_MODEL > state.model
        model = (
            os.getenv("OPENCODE_AUTOPILOT_MODEL_OVERRIDE")
            or os.getenv("OPENCODE_AUTOPILOT_MODEL")
            or state.model
        )
        
        # Phase 1: Fallback chain from policy orchestrator (if provided)
        fallback_chain_raw = os.getenv("OPENCODE_AUTOPILOT_FALLBACK_CHAIN", "")
        fallback_chain = [m.strip() for m in fallback_chain_raw.split(",") if m.strip()]
        
        # Try primary model first, then fallback chain
        output = None
        last_error = None
        models_to_try = [model] + fallback_chain if fallback_chain else [model]
        
        for attempt_model in models_to_try:
            try:
                output = _call_openai(model=attempt_model, system=DEFAULT_SYSTEM, user=prompt)
                # Success! Use this model's output
                model = attempt_model  # Update model to the one that succeeded
                break
            except Exception as exc:
                last_error = exc
                # Try next model in fallback chain
                continue
        
        if output is None:
            # All models failed
            raise RuntimeError(f"All models in fallback chain failed. Last error: {last_error}")
        
        commit_msg, patch = _parse_model_output(output)

        # Second-pass drift review (default on).
        review_enabled = os.getenv("OPENCODE_AUTOPILOT_REVIEW", "1").lower() not in {
            "0",
            "false",
            "no",
            "off",
        }
        review_text = ""
        if review_enabled:
            ok, review = _review_patch(
                model=model,
                objective=objective,
                commit_msg=commit_msg,
                patch=patch,
            )
            review_text = review
            if not ok:
                _write_text(
                    pause_path,
                    "PAUSED: drift review failed\n\n" + review.strip() + "\n",
                )
                _write_checkpoint(
                    run_state_path,
                    state,
                    commit=None,
                    summary="Paused (drift review)",
                )
                return 2

        # Persist the model output for audit/debug (never committed).
        try:
            ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            audit_path = Path(".opencode") / "runs" / f"{ts}-iter{iterations}.txt"
            audit_path.parent.mkdir(parents=True, exist_ok=True)
            audit_path.write_text(
                "COMMIT:\n"
                + commit_msg
                + "\n\nPATCH:\n"
                + patch
                + "\n\nRAW_OUTPUT:\n"
                + output
                + ("\n\nREVIEW:\n" + review_text if review_enabled else ""),
                encoding="utf-8",
            )
        except Exception:
            pass

        if commit_msg.strip().upper() == "PAUSE":
            # Apply the pause diff if provided.
            if patch.strip():
                _apply_patch(patch)
                _run("git add -A", check=False)
            _write_text(pause_path, output + "\n")
            _write_checkpoint(run_state_path, state, commit=None, summary="Paused")
            return 2

        # Apply patch.
        try:
            _apply_patch_backend(backend, patch)
        except Exception as exc:
            _write_text(
                pause_path,
                f"PAUSED: patch apply failed\n\n{exc}\n",
            )
            _write_checkpoint(run_state_path, state, commit=None, summary="Paused")
            return 2

        # Scope checks.
        changed = _backend_changed_files(backend)
        for f in changed:
            if not _is_allowed(f, state.allow_paths) or _is_denied(f, state.deny_globs):
                _write_text(
                    pause_path,
                    f"Blocked: change touches disallowed path: {f}\n\nCommit msg: {commit_msg}\n",
                )
                _write_checkpoint(run_state_path, state, commit=None, summary="Blocked")
                return 3

        if len(changed) > state.max_files_changed:
            _write_text(
                pause_path,
                f"Blocked: too many files changed ({len(changed)} > {state.max_files_changed}).\n",
            )
            _write_checkpoint(run_state_path, state, commit=None, summary="Blocked")
            return 3

        net = _net_lines(_backend_numstat(backend))
        if net > state.max_net_lines:
            _write_text(
                pause_path,
                f"Blocked: patch too large ({net} net lines > {state.max_net_lines}).\n",
            )
            _write_checkpoint(run_state_path, state, commit=None, summary="Blocked")
            return 3

        # Gates.
        try:
            _run_gate_backend(backend, state.acceptance_gate, task_id=task_id)
        except Exception as exc:
            _write_text(
                pause_path,
                "PAUSED: acceptance gate failed\n\n" + str(exc) + "\n",
            )
            _write_checkpoint(run_state_path, state, commit=None, summary="Paused")
            return 2

        # Commit + push.
        try:
            backend.run("git add -A", timeout_sec=120)
            staged = _backend_git(backend, "diff --staged --name-only").splitlines()
            for p in staged:
                if _is_denied(p, state.deny_globs):
                    raise RuntimeError(f"Refusing to commit denied path: {p}")
            if not staged:
                raise RuntimeError("No staged changes to commit")

            # Commit message via file (safer quoting).
            backend.write_text(
                ".opencode/_commit_msg.txt",
                commit_msg.strip() + "\n",
                overwrite=True,
            )
            code, out, err = backend.run(
                "git commit -F .opencode/_commit_msg.txt",
                timeout_sec=120,
            )
            if code != 0:
                raise RuntimeError(f"git commit failed\n{err}\n{out}")

            sha = _backend_git(backend, "rev-parse HEAD").strip()
            code, out, err = backend.run("git push", timeout_sec=240)
            if code != 0:
                raise RuntimeError(f"git push failed\n{err}\n{out}")

            _write_checkpoint(
                run_state_path,
                state,
                commit=sha,
                summary=f"Committed {sha[:8]}: {commit_msg}",
            )
        except Exception as exc:
            _write_text(
                pause_path,
                "PAUSED: commit/push failed\n\n" + str(exc) + "\n",
            )
            _write_checkpoint(run_state_path, state, commit=None, summary="Paused")
            return 2

    _write_checkpoint(run_state_path, state, commit=None, summary="Time budget reached")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
