#!/usr/bin/env bash
set -euo pipefail

guardrails_json="artifacts/diagnostics/governance_guardrails_status.json"
readiness_json="artifacts/diagnostics/readiness_status.json"
meta_json_out="artifacts/diagnostics/governance_meta_gate_status.json"
single_writer_capability="game.command"
enforce_single_writer=0
run_suggestions=1
run_digest=1
run_readiness=1
suggestions_current_repo_only=1
dry_run=0

usage() {
  cat <<'USAGE'
Usage:
  scripts/governance/governance_meta_gate.sh [options]

Runs a portable policy-gate-equivalent command chain without requiring `make`:
1) governance guardrails
2) suggestions sync sweep
3) weekly digest refresh
4) readiness artifact refresh
5) unified meta-gate status artifact write

Options:
  --guardrails-json <path>            Guardrails JSON output path
                                      (default: artifacts/diagnostics/governance_guardrails_status.json)
  --readiness-json <path>             Readiness JSON output path
                                      (default: artifacts/diagnostics/readiness_status.json)
  --meta-json-out <path>              Meta-gate status output path
                                      (default: artifacts/diagnostics/governance_meta_gate_status.json)
  --enforce-single-writer             Enable strict single-writer enforcement in guardrails step
  --single-writer-capability <name>   Capability used with --enforce-single-writer
                                      (default: game.command)
  --skip-suggestions                  Skip suggestions sync sweep
  --workspace-suggestions             Run suggestions sweep across workspace (default is current repo only)
  --skip-digest                       Skip weekly digest refresh
  --skip-readiness                    Skip readiness artifact refresh
  --dry-run                           Print command chain without executing it
  -h, --help                          Show help
USAGE
}

run_cmd() {
  if [[ "$dry_run" -eq 1 ]]; then
    printf '[dry-run]'
    printf ' %q' "$@"
    printf '\n'
    return 0
  fi
  "$@"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --guardrails-json)
      guardrails_json="${2:-}"
      shift 2
      ;;
    --readiness-json)
      readiness_json="${2:-}"
      shift 2
      ;;
    --meta-json-out)
      meta_json_out="${2:-}"
      shift 2
      ;;
    --enforce-single-writer)
      enforce_single_writer=1
      shift
      ;;
    --single-writer-capability)
      single_writer_capability="${2:-}"
      shift 2
      ;;
    --skip-suggestions)
      run_suggestions=0
      shift
      ;;
    --workspace-suggestions)
      suggestions_current_repo_only=0
      shift
      ;;
    --skip-digest)
      run_digest=0
      shift
      ;;
    --skip-readiness)
      run_readiness=0
      shift
      ;;
    --dry-run)
      dry_run=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$repo_root" ]]; then
  echo "error: run inside a git repository" >&2
  exit 1
fi
cd "$repo_root"

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 is required" >&2
  exit 1
fi

guardrails_cmd=(
  bash scripts/check_governance_guardrails.sh
  --emit-json "$guardrails_json"
)
if [[ "$enforce_single_writer" -eq 1 ]]; then
  guardrails_cmd+=(
    --enforce-single-writer
    --single-writer-capability "$single_writer_capability"
  )
fi

suggestions_cmd=(python3 scripts/governance/orchestrator_suggestions_sync_sweep.py)
if [[ "$suggestions_current_repo_only" -eq 1 ]]; then
  suggestions_cmd+=(--current-repo-only)
fi

digest_cmd=(python3 scripts/governance/orchestrator_weekly_digest.py)
readiness_cmd=(
  python3 scripts/governance/build_readiness_status.py
  --json-out "$readiness_json"
)

echo "[meta-gate] governance guardrails"
run_cmd "${guardrails_cmd[@]}"

if [[ "$run_suggestions" -eq 1 ]]; then
  echo "[meta-gate] suggestions sync sweep"
  run_cmd "${suggestions_cmd[@]}"
fi

if [[ "$run_digest" -eq 1 ]]; then
  echo "[meta-gate] weekly digest refresh"
  run_cmd "${digest_cmd[@]}"
fi

if [[ "$run_readiness" -eq 1 ]]; then
  echo "[meta-gate] readiness refresh"
  run_cmd "${readiness_cmd[@]}"
fi

if [[ "$dry_run" -eq 1 ]]; then
  echo "[meta-gate] dry-run complete"
  exit 0
fi

mkdir -p "$(dirname "$meta_json_out")"
python3 - "$meta_json_out" "$guardrails_json" "$readiness_json" "$run_suggestions" "$run_digest" "$run_readiness" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

out = Path(sys.argv[1])
guardrails = Path(sys.argv[2])
readiness = Path(sys.argv[3])
run_suggestions = bool(int(sys.argv[4]))
run_digest = bool(int(sys.argv[5]))
run_readiness = bool(int(sys.argv[6]))

payload = {
    "schemaName": "GovernanceMetaGateStatus",
    "schemaVersion": "1.0.0",
    "generatedUtc": datetime.now(timezone.utc).isoformat(),
    "ok": True,
    "checks": {
        "guardrails": True,
        "suggestionsSync": run_suggestions,
        "weeklyDigest": run_digest,
        "readiness": run_readiness,
    },
    "artifacts": {
        "guardrailsJson": str(guardrails),
        "readinessJson": str(readiness),
        "suggestionsSyncReport": "artifacts/diagnostics/suggestions_sync_sweep_report.json",
        "weeklyDigestJson": "artifacts/diagnostics/weekly_orchestrator_digest_latest.json",
    },
}
out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"[ok] meta-gate status json: {out.resolve()}")
PY

echo "[meta-gate] done"
