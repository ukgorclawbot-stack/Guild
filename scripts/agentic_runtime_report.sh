#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

json_mode=0
quiet_mode=0

usage() {
  cat <<'EOF'
Usage: bash scripts/agentic_runtime_report.sh [options]

Options:
  -Json         Emit JSON payload.
  -Quiet        Emit summary only.
  -h | --help   Show help.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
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

"${python_bin}" - "${PROJECT_ROOT}" "${json_mode}" "${quiet_mode}" <<'PY'
from __future__ import annotations

import json
import os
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
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _pid_value(path: Path) -> int | None:
    if not path.exists():
        return None
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except Exception:
        return None


def _pid_running(path: Path) -> tuple[bool, int | None]:
    pid = _pid_value(path)
    if pid is None:
        return False, None
    try:
        os.kill(pid, 0)
        return True, pid
    except Exception:
        return False, pid


def main() -> int:
    project_root = Path(sys.argv[1]).resolve()
    json_mode = bool(int(sys.argv[2]))
    quiet_mode = bool(int(sys.argv[3]))

    status = _load_json(project_root / "artifacts" / "agentic_resource_status.json")
    watch_state = _load_json(project_root / "artifacts" / "agentic_auto_watch.state.json")
    envelope = _load_json(project_root / "artifacts" / "agent_session_envelope.json")
    failure_cache = _load_json(project_root / "artifacts" / "lmstudio_load_target_failures.json")
    repo_scope_report = _load_json(project_root / "artifacts" / "diagnostics" / "repo_scope_validation_health.json")

    rg_running, rg_pid = _pid_running(project_root / "artifacts" / "rg_governor.pid")
    lm_running, lm_pid = _pid_running(project_root / "artifacts" / "lm_memory_guard.pid")
    watch_running, watch_pid = _pid_running(project_root / "artifacts" / "agentic_auto_watch.pid")
    guard_running, guard_pid = _pid_running(project_root / "artifacts" / "agentic_auto_watch_guard.pid")

    route = str((status or {}).get("route_status") or "unknown")
    reason = str((status or {}).get("route_reason") or "unknown")
    session_tag = str((status or {}).get("session_tag") or "unknown")
    model = str((status or {}).get("openai_model") or os.environ.get("OPENAI_MODEL") or "unknown")
    prefer_local = (status or {}).get("prefer_local")

    status_age_minutes = None
    stamp = (status or {}).get("timestamp")
    if isinstance(stamp, str):
        try:
            ts = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            status_age_minutes = round((datetime.now(timezone.utc) - ts.astimezone(timezone.utc)).total_seconds() / 60.0, 2)
        except Exception:
            pass

    cpu = _to_float((status or {}).get("route_cpu"))
    mem = _to_float((status or {}).get("route_memory"))
    gpu = _to_float((status or {}).get("route_gpu"))
    gpu_mem = _to_float((status or {}).get("route_gpu_memory"))
    ide_cpu = _to_float(((envelope or {}).get("metrics") or {}).get("ide_cpu_percent"))
    gpu_offload_intent = _to_float(((watch_state or {}).get("metrics") or {}).get("gpu_offload_intent"))
    if gpu_offload_intent is None:
        gpu_offload_intent = _to_float(((envelope or {}).get("resource_mode") or {}).get("gpu_offload_intent"))
    focus_window_active = ((watch_state or {}).get("metrics") or {}).get("focus_window_active")
    if focus_window_active is None:
        focus_window_active = ((envelope or {}).get("resource_mode") or {}).get("focus_window_active")

    watch_next = _to_float((watch_state or {}).get("poll_next_seconds"))
    tune_active = (watch_state or {}).get("auto_tune_active")
    tune_samples = _to_float((watch_state or {}).get("auto_tune_history_samples"))
    tune_min = _to_float((watch_state or {}).get("auto_tune_min_samples"))
    tune_warming = (watch_state or {}).get("auto_tune_warming")
    tune_warm_remaining = None
    if tune_samples is not None and tune_min is not None:
        tune_warm_remaining = max(0, int(tune_min) - int(tune_samples))

    repo_scope_status = "unknown"
    repo_scope_ok = None
    repo_scope_count = None
    repo_scope_max = None
    repo_scope_allow_any = None
    repo_scope_warnings = 0
    repo_scope_errors = 0
    if repo_scope_report:
        if "ok" in repo_scope_report:
            repo_scope_ok = bool(repo_scope_report.get("ok"))
            repo_scope_status = "ok" if repo_scope_ok else "failed"
        repos = repo_scope_report.get("repos")
        if isinstance(repos, list):
            repo_scope_count = len(repos)
        repo_scope_max = _to_float(repo_scope_report.get("max_repos"))
        if "allow_any" in repo_scope_report:
            repo_scope_allow_any = bool(repo_scope_report.get("allow_any"))
        warnings = repo_scope_report.get("warnings")
        if isinstance(warnings, list):
            repo_scope_warnings = len(warnings)
        errors = repo_scope_report.get("errors")
        if isinstance(errors, list):
            repo_scope_errors = len(errors)

    failure_entries = []
    models = (failure_cache or {}).get("models")
    if isinstance(models, dict):
        for model_key, targets in models.items():
            if not isinstance(targets, dict):
                continue
            for target_key, entry in targets.items():
                if not isinstance(entry, dict):
                    continue
                failure_entries.append(
                    {
                        "model": str(model_key),
                        "target": str(entry.get("target") or target_key),
                        "failures": int(entry.get("failures") or 0),
                        "last_failure": entry.get("last_failure"),
                    }
                )
    failure_entries.sort(key=lambda item: (item["failures"], str(item.get("last_failure") or "")), reverse=True)
    failure_top = failure_entries[:5]

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "route": {
            "status": route,
            "reason": reason,
            "session_tag": session_tag,
            "model": model,
            "prefer_local": prefer_local,
            "status_age_minutes": status_age_minutes,
        },
        "guards": {
            "rg_governor": rg_running,
            "rg_governor_pid": rg_pid,
            "lm_memory_guard": lm_running,
            "lm_memory_guard_pid": lm_pid,
            "adaptive_watch": watch_running,
            "adaptive_watch_pid": watch_pid,
            "adaptive_watch_guard": guard_running,
            "adaptive_watch_guard_pid": guard_pid,
        },
        "metrics": {
            "cpu_percent": cpu,
            "memory_percent": mem,
            "gpu_percent": gpu,
            "gpu_memory_percent": gpu_mem,
            "ide_cpu_percent": ide_cpu,
            "gpu_offload_intent": gpu_offload_intent,
            "focus_window_active": focus_window_active,
        },
        "watch": {
            "next_poll_seconds": watch_next,
            "auto_tune_active": tune_active,
            "auto_tune_samples": tune_samples,
            "auto_tune_min_samples": tune_min,
            "auto_tune_warming": tune_warming,
            "auto_tune_warm_remaining_samples": tune_warm_remaining,
        },
        "repo_scope": {
            "status": repo_scope_status,
            "ok": repo_scope_ok,
            "repo_count": repo_scope_count,
            "max_repos": repo_scope_max,
            "allow_any": repo_scope_allow_any,
            "warnings": repo_scope_warnings,
            "errors": repo_scope_errors,
            "report_path": str(project_root / "artifacts" / "diagnostics" / "repo_scope_validation_health.json"),
        },
        "lmstudio_load_failure_cache": {
            "path": str(project_root / "artifacts" / "lmstudio_load_target_failures.json"),
            "entries": len(failure_entries),
            "top_entries": failure_top,
        },
    }

    summary = (
        f"AAS_RUNTIME route={route} reason={reason} session={session_tag} model={model} "
        f"prefer_local={prefer_local} scope={repo_scope_status} "
        f"guards=rg:{rg_running},lm:{lm_running},watch:{watch_running},guard:{guard_running} "
        f"poll={watch_next}s tune={tune_active}({tune_samples}/{tune_min}) "
        f"warm={tune_warming} remain={tune_warm_remaining} cpu={cpu} mem={mem} "
        f"gpu={gpu}/{gpu_mem} ide={ide_cpu} intent={gpu_offload_intent} "
        f"focus={focus_window_active} fail_cache={len(failure_entries)}"
    )

    if json_mode:
        print(json.dumps(payload, indent=2))
        return 0
    if quiet_mode:
        print(summary)
        return 0

    print(summary)
    if failure_top:
        print("Top failure-cache entries:")
        for row in failure_top:
            print(f"- {row['model']} :: {row['target']} (failures={row['failures']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
PY
