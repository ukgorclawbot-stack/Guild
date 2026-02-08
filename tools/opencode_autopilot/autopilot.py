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

import httpx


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


def _run(cmd: str, *, check: bool = True) -> subprocess.CompletedProcess:
    shell_meta = {"|", "&", ">", "<"}
    use_shell = any(ch in cmd for ch in shell_meta)
    if use_shell:
        return subprocess.run(
            cmd,
            shell=True,
            text=True,
            capture_output=True,
            check=check,
        )

    args = shlex.split(cmd, posix=(os.name != "nt"))
    return subprocess.run(
        args,
        shell=False,
        text=True,
        capture_output=True,
        check=check,
    )


def _git(cmd: str, *, check: bool = True) -> str:
    # Avoid `shell=True` for git commands.
    args = ["git", *shlex.split(cmd, posix=(os.name != "nt"))]
    return subprocess.run(
        args,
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

    if os.getenv("OPENAI_API_KEY"):
        return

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

    explicit = os.getenv("OPENCODE_AUTOPILOT_API_KEY")
    if explicit:
        return explicit
    if _looks_like_local_agent_host(base_url):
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
    if base.endswith("/v1"):
        return base + "/responses"
    return base + "/v1/responses"


def _load_state_template(path: Path) -> State:
    raw = json.loads(_read_text(path))
    return State(
        objective_file=raw["objective_file"],
        allow_paths=list(raw.get("allow_paths") or []),
        deny_globs=list(raw.get("deny_globs") or []),
        branch_mode=str(raw.get("branch_mode") or "branch-only"),
        max_files_changed=int(raw.get("max_files_changed") or 10),
        max_net_lines=int(raw.get("max_net_lines") or 400),
        acceptance_gate=list(raw.get("acceptance_gate") or []),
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

    # Extract text from Responses API output.
    text_parts: List[str] = []
    for item in data.get("output", []) or []:
        for c in item.get("content", []) or []:
            if c.get("type") == "output_text":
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
    _ensure_not_on_master()

    template_path = Path(args.state)
    state = _load_state_template(template_path)
    if args.time_budget_min is not None:
        state.time_budget_minutes = int(args.time_budget_min)
    if args.iterations is not None:
        state.max_iterations = int(args.iterations)

    objective_path = Path(state.objective_file)
    objective = _read_text(objective_path) if objective_path.exists() else ""
    if not objective.strip():
        raise SystemExit(f"Objective file missing/empty: {objective_path}")

    run_state_path = Path(".opencode") / "autopilot_state.json"
    pause_path = Path(".opencode") / "PAUSED.md"
    stop_path = Path(".opencode") / "STOP"

    t0 = time.time()
    deadline = t0 + (state.time_budget_minutes * 60)
    iterations = 0

    while time.time() < deadline and iterations < state.max_iterations:
        iterations += 1

        if stop_path.exists():
            _write_checkpoint(run_state_path, state, commit=None, summary="Stopped")
            return 0

        # Re-ground every loop.
        objective = _read_text(objective_path)
        snap = _repo_snapshot()
        prompt = _build_prompt(objective, snap)

        model = os.getenv("OPENCODE_AUTOPILOT_MODEL", state.model)
        output = _call_openai(model=model, system=DEFAULT_SYSTEM, user=prompt)
        commit_msg, patch = _parse_model_output(output)

        # Second-pass drift review (default on).
        review_enabled = os.getenv("OPENCODE_AUTOPILOT_REVIEW", "1").lower() not in {
            "0",
            "false",
            "no",
            "off",
        }
        if review_enabled:
            ok, review = _review_patch(
                model=model,
                objective=objective,
                commit_msg=commit_msg,
                patch=patch,
            )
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
            _apply_patch(patch)
        except Exception as exc:
            _write_text(
                pause_path,
                f"PAUSED: patch apply failed\n\n{exc}\n",
            )
            _write_checkpoint(run_state_path, state, commit=None, summary="Paused")
            return 2

        # Scope checks.
        changed = _changed_files()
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

        net = _net_lines(_numstat())
        if net > state.max_net_lines:
            _write_text(
                pause_path,
                f"Blocked: patch too large ({net} net lines > {state.max_net_lines}).\n",
            )
            _write_checkpoint(run_state_path, state, commit=None, summary="Blocked")
            return 3

        # Gates.
        try:
            _run_gate(state.acceptance_gate)
        except Exception as exc:
            _write_text(
                pause_path,
                "PAUSED: acceptance gate failed\n\n" + str(exc) + "\n",
            )
            _write_checkpoint(run_state_path, state, commit=None, summary="Paused")
            return 2

        # Commit + push.
        try:
            sha = _stage_and_commit(commit_msg, state.deny_globs)
            _push()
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
