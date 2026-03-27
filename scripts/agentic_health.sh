#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

max_status_age_minutes=20
max_repo_scope=8
strict_repo_allowlist=0
skip_repo_scope_check=0
json_mode=0
quiet_mode=0

usage() {
  cat <<'EOF'
Usage: bash scripts/agentic_health.sh [options]

Options:
  -MaxStatusAgeMinutes <n>  Maximum accepted status age (default: 20).
  -MaxRepoScope <n>         Maximum repo scope for validation (default: 8).
  -StrictRepoAllowlist      Do not pass --allow-any to repo scope validator.
  -SkipRepoScopeCheck       Skip repo scope validation.
  -Json                     Emit JSON payload.
  -Quiet                    Emit summary only.
  -h | --help               Show help.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -MaxStatusAgeMinutes|--max-status-age-minutes)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      max_status_age_minutes="$2"
      shift 2
      ;;
    -MaxRepoScope|--max-repo-scope)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      max_repo_scope="$2"
      shift 2
      ;;
    -StrictRepoAllowlist|--strict-repo-allowlist)
      strict_repo_allowlist=1
      shift
      ;;
    -SkipRepoScopeCheck|--skip-repo-scope-check)
      skip_repo_scope_check=1
      shift
      ;;
    -Json|--json)
      json_mode=1
      shift
      ;;
    -Quiet|--quiet)
      quiet_mode=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

resolve_python() {
  local candidate
  local -a candidates=(
    "${PROJECT_ROOT}/.venv_wsl/bin/python"
    "${PROJECT_ROOT}/.venv/bin/python"
    "python3"
    "python"
  )
  for candidate in "${candidates[@]}"; do
    if command -v "${candidate}" >/dev/null 2>&1; then
      if "${candidate}" --version >/dev/null 2>&1; then
        printf '%s\n' "${candidate}"
        return 0
      fi
    elif [[ -x "${candidate}" ]]; then
      if "${candidate}" --version >/dev/null 2>&1; then
        printf '%s\n' "${candidate}"
        return 0
      fi
    fi
  done
  return 1
}

if ! python_bin="$(resolve_python)"; then
  echo "error: Python runtime not found." >&2
  exit 1
fi

"${python_bin}" - "${PROJECT_ROOT}" "${max_status_age_minutes}" "${max_repo_scope}" "${strict_repo_allowlist}" "${skip_repo_scope_check}" "${json_mode}" "${quiet_mode}" <<'PY'
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return raw if isinstance(raw, dict) else None


def _pid_running(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _resolve_python(project_root: Path) -> str:
    candidates = [
        project_root / ".venv_wsl" / "bin" / "python",
        project_root / ".venv" / "bin" / "python",
        "python3",
        "python",
    ]
    for candidate in candidates:
        if isinstance(candidate, Path):
            if candidate.exists() and os.access(candidate, os.X_OK):
                return str(candidate)
        else:
            probe = subprocess.run(
                [candidate, "--version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if probe.returncode == 0:
                return candidate
    return sys.executable


def main() -> int:
    project_root = Path(sys.argv[1]).resolve()
    max_status_age_minutes = int(sys.argv[2])
    max_repo_scope = int(sys.argv[3])
    strict_repo_allowlist = bool(int(sys.argv[4]))
    skip_repo_scope_check = bool(int(sys.argv[5]))
    json_mode = bool(int(sys.argv[6]))
    quiet_mode = bool(int(sys.argv[7]))

    status_file = project_root / "artifacts" / "agentic_resource_status.json"
    envelope_file = project_root / "artifacts" / "agent_session_envelope.json"
    watch_state_file = project_root / "artifacts" / "agentic_auto_watch.state.json"
    repo_scope_report = project_root / "artifacts" / "diagnostics" / "repo_scope_validation_health.json"

    rg_running = _pid_running(project_root / "artifacts" / "rg_governor.pid")
    lm_running = _pid_running(project_root / "artifacts" / "lm_memory_guard.pid")
    watch_running = _pid_running(project_root / "artifacts" / "agentic_auto_watch.pid")
    guard_running = _pid_running(project_root / "artifacts" / "agentic_auto_watch_guard.pid")

    issues: list[str] = []
    if not rg_running:
        issues.append("rg governor not running")
    if not watch_running:
        issues.append("adaptive watch manager not running")

    status = _load_json(status_file)
    envelope = _load_json(envelope_file)
    watch_state = _load_json(watch_state_file)

    if status is None:
        issues.append("status file missing or unreadable")
    if envelope is None:
        issues.append("session envelope missing or unreadable")

    route = str((status or {}).get("route_status") or "unknown")
    reason = str((status or {}).get("route_reason") or "unknown")
    session_tag = str((status or {}).get("session_tag") or "unknown")
    model = str((status or {}).get("openai_model") or os.environ.get("OPENAI_MODEL") or "unknown")

    if session_tag != "cloud-first" and not lm_running:
        issues.append("LM memory guard not running")

    status_stamp = (status or {}).get("timestamp")
    if isinstance(status_stamp, str):
        try:
            stamp = datetime.fromisoformat(status_stamp.replace("Z", "+00:00"))
            age_minutes = round((datetime.now(timezone.utc) - stamp.astimezone(timezone.utc)).total_seconds() / 60.0, 2)
            if age_minutes > max_status_age_minutes:
                issues.append(f"status is stale ({age_minutes}m old)")
        except Exception:
            pass

    cpu = _to_float((status or {}).get("route_cpu"))
    mem = _to_float((status or {}).get("route_memory"))
    gpu = _to_float((status or {}).get("route_gpu"))
    gpu_mem = _to_float((status or {}).get("route_gpu_memory"))
    ide_cpu = _to_float(((envelope or {}).get("metrics") or {}).get("ide_cpu_percent"))
    watch_next = _to_float((watch_state or {}).get("poll_next_seconds"))
    tune_active = (watch_state or {}).get("auto_tune_active")
    tune_samples = _to_float((watch_state or {}).get("auto_tune_history_samples"))
    tune_min = _to_float((watch_state or {}).get("auto_tune_min_samples"))
    tune_warming = (watch_state or {}).get("auto_tune_warming")
    warm_remaining = None
    if tune_samples is not None and tune_min is not None:
        warm_remaining = max(0, int(tune_min) - int(tune_samples))

    repo_scope_status = "skipped" if skip_repo_scope_check else "unchecked"
    repo_scope_mode = "allowlist" if strict_repo_allowlist else "count-only"
    repo_scope_ok = None
    repo_scope_count = None

    if not skip_repo_scope_check:
        validator = project_root / "scripts" / "workspace" / "validate_repo_scope.py"
        repos_file = project_root / "config" / "workspace" / "repos.txt"
        if not validator.exists():
            repo_scope_status = "validator-missing"
            issues.append("repo scope validator missing")
        else:
            python_bin = _resolve_python(project_root)
            cmd = [
                python_bin,
                str(validator),
                "--repo-root",
                str(project_root),
                "--repos-file",
                str(repos_file),
                "--require-primary",
                "--max-repos",
                str(max_repo_scope),
                "--json-out",
                str(repo_scope_report),
            ]
            if not strict_repo_allowlist:
                cmd.append("--allow-any")
            run = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if repo_scope_report.exists():
                report = _load_json(repo_scope_report) or {}
                repo_scope_ok = bool(report.get("ok")) if "ok" in report else None
                repos = report.get("repos")
                if isinstance(repos, list):
                    repo_scope_count = len(repos)
            if run.returncode == 0:
                repo_scope_status = "ok"
            else:
                repo_scope_status = "failed"
                issues.append(f"repo scope check failed (mode={repo_scope_mode} max_repos={max_repo_scope})")

    state = "GREEN" if not issues else "NEEDS_ACTION"
    summary = (
        f"AAS_HEALTH {state} route={route} reason={reason} scope={repo_scope_status} "
        f"scope_mode={repo_scope_mode} repo_count={repo_scope_count} max_repos={max_repo_scope} "
        f"rg={'up' if rg_running else 'down'} lm={'up' if lm_running else 'down'} "
        f"watch={'up' if watch_running else 'down'} guard={'up' if guard_running else 'down'} "
        f"next_poll_s={watch_next} tune={tune_active}({tune_samples}/{tune_min}) "
        f"warm={tune_warming} remain={warm_remaining} model={model} cpu={cpu} mem={mem} "
        f"gpu={gpu}/{gpu_mem} ide={ide_cpu}"
    )

    if json_mode:
        payload = {
            "state": state,
            "summary": summary,
            "route": route,
            "reason": reason,
            "model": model,
            "session_tag": session_tag,
            "repo_scope": {
                "status": repo_scope_status,
                "mode": repo_scope_mode,
                "ok": repo_scope_ok,
                "repo_count": repo_scope_count,
                "max_repos": max_repo_scope,
                "report": str(repo_scope_report),
            },
            "guards": {
                "rg_governor": rg_running,
                "lm_memory_guard": lm_running,
                "adaptive_watch": watch_running,
                "adaptive_watch_guard": guard_running,
            },
            "issues": issues,
        }
        print(json.dumps(payload, indent=2))
        return 0

    if quiet_mode:
        print(summary)
        return 0

    print(summary)
    if issues:
        for issue in issues:
            print(f"- {issue}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
PY
