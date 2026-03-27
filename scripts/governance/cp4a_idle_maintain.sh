#!/usr/bin/env bash
set -euo pipefail

iterations=1
sleep_sec=0
active_refresh=0
max_snapshots=20
session_memory_path=""
run_strict_baseline=1
dry_run=0
require_green_status=0
expected_rollback_pilot_prefix="chimera_v2_cp4a_"

usage() {
  cat <<'USAGE'
Usage:
  scripts/governance/cp4a_idle_maintain.sh [options]

Runs low-risk CP4-A continuity maintenance between directed prompts:
1) collector refresh
2) canary snapshot append (with retention)
3) blocker snapshot rebuild
4) doc/unified consistency check (strict)
5) artifact schema validation (strict)
6) refresh-loop delta emission
7) one-screen status print

Options:
  --iterations <n>            Refresh loop iterations (default: 1)
  --sleep-sec <n>             Sleep seconds between loop iterations (default: 0)
  --active-refresh            Run refresh loop commands (default is --no-run)
  --max-snapshots <n>         Keep most recent N canary snapshots (default: 20)
  --session-memory <path>     Optional session memory path for delta append
  --skip-strict-baseline      Skip strict single-writer baseline refresh
  --require-green-status      Fail when status summary is not GREEN
  --expected-rollback-pilot-prefix <prefix>
                              Expected rollback pilotId prefix for fail-closed status summary
  --dry-run                   Print command chain without executing it
  -h, --help                  Show help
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
    --iterations)
      iterations="${2:-}"
      shift 2
      ;;
    --sleep-sec)
      sleep_sec="${2:-}"
      shift 2
      ;;
    --active-refresh)
      active_refresh=1
      shift
      ;;
    --max-snapshots)
      max_snapshots="${2:-}"
      shift 2
      ;;
    --session-memory)
      session_memory_path="${2:-}"
      shift 2
      ;;
    --skip-strict-baseline)
      run_strict_baseline=0
      shift
      ;;
    --dry-run)
      dry_run=1
      shift
      ;;
    --require-green-status)
      require_green_status=1
      shift
      ;;
    --expected-rollback-pilot-prefix)
      expected_rollback_pilot_prefix="${2:-}"
      shift 2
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

if [[ "$run_strict_baseline" -eq 1 ]]; then
  echo "[cp4a-idle] strict baseline"
  run_cmd bash scripts/check_governance_guardrails.sh \
    --enforce-single-writer \
    --single-writer-capability game.command \
    --emit-json artifacts/diagnostics/governance_guardrails_status.json
fi

echo "[cp4a-idle] collector refresh"
run_cmd python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py

echo "[cp4a-idle] append canary snapshot"
run_cmd python3 scripts/governance/append_composition_maelstrom_cp3_canary_status.py \
  --max-snapshots "$max_snapshots"

echo "[cp4a-idle] build blocker snapshot"
run_cmd python3 scripts/governance/build_composition_maelstrom_cp4a_blocker_snapshot.py

echo "[cp4a-idle] strict doc consistency"
run_cmd python3 scripts/governance/check_composition_maelstrom_doc_consistency.py --strict

echo "[cp4a-idle] refresh loop delta"
loop_cmd=(
  python3 scripts/governance/run_cp4a_evidence_refresh_loop.py
  --iterations "$iterations"
  --sleep-sec "$sleep_sec"
)
if [[ "$active_refresh" -eq 0 ]]; then
  loop_cmd+=(--no-run)
fi
if [[ -n "$session_memory_path" ]]; then
  loop_cmd+=(--session-memory-path "$session_memory_path")
fi
run_cmd "${loop_cmd[@]}"

echo "[cp4a-idle] strict artifact schema validation"
run_cmd python3 scripts/governance/validate_composition_maelstrom_artifact_schemas.py --strict

echo "[cp4a-idle] status summary"
summary_cmd=(python3 scripts/governance/print_cp4a_status.py)
if [[ "$require_green_status" -eq 1 ]]; then
  summary_cmd+=(--require-green)
  if [[ -n "$expected_rollback_pilot_prefix" ]]; then
    summary_cmd+=(--expected-rollback-pilot-prefix "$expected_rollback_pilot_prefix")
  fi
fi
run_cmd "${summary_cmd[@]}"

echo "[cp4a-idle] done"
