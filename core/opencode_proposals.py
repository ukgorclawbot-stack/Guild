from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from loguru import logger

from core.opencode_client import OpenCodeClient


DEFAULT_SYSTEM = """You are OpenCode acting as an advisor inside AAS orchestration.

Output EXACTLY:
1) A single-line commit message.
2) A unified diff patch in a fenced code block with info string 'diff'.

Rules:
- Keep changes minimal and focused.
- Do NOT execute tools or perform side effects.
- If blocked, output a commit message 'PAUSE' and a diff that writes `.opencode/PAUSED.md` explaining the blocker.
"""


@dataclass
class OpenCodeProposal:
    commit_message: str
    patch: str
    raw_output: str
    session_id: str
    metadata: Dict[str, Any]


def _run_git(args: list[str], *, cwd: Path) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "git failed")
    return proc.stdout


def repo_snapshot(repo_root: Path) -> Dict[str, str]:
    """Small git snapshot used for proposal grounding."""

    return {
        "branch": _run_git(["branch", "--show-current"], cwd=repo_root).strip(),
        "status": _run_git(["status", "--porcelain=v1"], cwd=repo_root),
        "diff": _run_git(["diff"], cwd=repo_root),
        "staged": _run_git(["diff", "--staged"], cwd=repo_root),
        "log": _run_git(["log", "-20", "--oneline", "--decorate"], cwd=repo_root),
    }


def build_prompt(
    objective: str, snap: Dict[str, str], *, max_chars: int = 20000
) -> str:
    text = (
        "Objective (read and follow):\n"
        + (objective or "").strip()
        + "\n\n"
        + "Repo state:\n"
        + f"BRANCH: {snap.get('branch', '').strip()}\n"
        + "GIT_STATUS:\n"
        + (snap.get("status") or "(clean)")
        + "\n\nGIT_DIFF (unstaged):\n"
        + ((snap.get("diff") or "(none)")[:12000])
        + "\n\nGIT_DIFF (staged):\n"
        + ((snap.get("staged") or "(none)")[:12000])
        + "\n\nRECENT_LOG:\n"
        + (snap.get("log") or "")
        + "\n\n"
        + "Task: Propose ONE small batch and output commit message + unified diff."
    )
    return text[:max_chars]


def parse_model_output(text: str) -> Tuple[str, str]:
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    if not lines:
        raise ValueError("Empty model output")
    commit_msg = lines[0].strip()
    m = re.search(r"```diff[^\n]*\n(.*?)```", text, re.DOTALL)
    if not m:
        raise ValueError("Missing ```diff fenced block")
    patch = m.group(1)
    if not patch.endswith("\n"):
        patch += "\n"
    return commit_msg, patch


async def propose_patch(
    *,
    base_url: str,
    repo_root: Path,
    objective: str,
    model: Optional[Dict[str, str]] = None,
    agent: Optional[str] = None,
    enable_tools: bool = False,
    system: str = DEFAULT_SYSTEM,
) -> OpenCodeProposal:
    """Ask OpenCode server for a commit message + unified diff proposal."""

    client = OpenCodeClient(base_url, directory=str(repo_root), timeout_s=180)
    snap = repo_snapshot(repo_root)
    prompt = build_prompt(objective, snap)

    tools = None
    if not enable_tools:
        tools = {
            "bash": False,
            "read": False,
            "write": False,
            "edit": False,
            "grep": False,
            "glob": False,
            "webfetch": False,
            "task": False,
            "question": False,
            "todowrite": False,
            "apply_patch": False,
        }

    session = await client.create_session(title="aas:proposal")
    session_id = str(session.get("id") or "")
    if not session_id:
        raise RuntimeError("OpenCode returned empty session id")

    resp = await client.send_message(
        session_id,
        text=prompt,
        system=system,
        model=model,
        tools=tools,
        agent=agent,
    )
    raw_text = OpenCodeClient.extract_text(resp)
    if not raw_text:
        raw_text = json.dumps(resp, indent=2, ensure_ascii=True, default=str)
    commit_msg, patch = parse_model_output(raw_text)

    info = resp.get("info") if isinstance(resp.get("info"), dict) else {}
    metadata = {
        "session_id": session_id,
        "cost": info.get("cost") if isinstance(info, dict) else None,
        "tokens": info.get("tokens") if isinstance(info, dict) else None,
        "branch": snap.get("branch"),
    }
    logger.debug(f"OpenCode proposal created (session={session_id})")
    return OpenCodeProposal(
        commit_message=commit_msg,
        patch=patch,
        raw_output=raw_text,
        session_id=session_id,
        metadata=metadata,
    )
