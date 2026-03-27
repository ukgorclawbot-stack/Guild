#!/usr/bin/env bash
set -euo pipefail

pilot_id="chimera_v2_cp4a_cycle"
source_repo="AaroneousAutomationSuite"
target_repo="Maelstrom"
run_restore=1
run_canary_append=1
run_blocker_snapshot=1
run_doc_consistency=1
run_schema_validation=1
run_status_summary=1
session_memory_path=""
max_snapshots=""
dry_run=0
require_green_status=0
rollback_evidence_json_out="artifacts/diagnostics/promotion_rollback_evidence_cp4a.json"
expected_rollback_pilot_prefix="chimera_v2_cp4a_"

usage() {
  cat <<'USAGE'
Usage:
  scripts/governance/cp4a_aas_lane.sh [options]

Runs the CP4-A AAS lane command chain:
1) strict single-writer guardrail
2) rollback evidence capture (apply)
3) CP4-A collector refresh
4) strict-state restore + collector refresh
5) optional canary snapshot append + blocker snapshot
6) strict doc consistency + strict artifact schema validation + status summary

Options:
  --pilot-id <id>             Rollback evidence pilot id (default: chimera_v2_cp4a_cycle)
  --source-repo <name>        Source repo label (default: AaroneousAutomationSuite)
  --target-repo <name>        Target repo label (default: Maelstrom)
  --session-memory <path>     Optional session memory path for refresh-loop delta append
  --skip-restore              Skip strict restore command after rollback drill
  --skip-canary-append        Skip auto-append update for CP3 canary status doc
  --skip-blocker-snapshot     Skip CP4-A blocker snapshot generation
  --skip-doc-consistency      Skip strict doc consistency check
  --skip-schema-validation    Skip strict artifact schema validation
  --skip-status-summary       Skip one-screen CP4-A status summary
  --max-snapshots <n>         Retain only N latest canary snapshots (passed to append script)
  --require-green-status      Fail when status summary is not GREEN
  --rollback-evidence-json-out <path>
                              Rollback evidence JSON output path (default: artifacts/diagnostics/promotion_rollback_evidence_cp4a.json)
  --expected-rollback-pilot-prefix <prefix>
                              Expected rollback pilotId prefix for fail-closed status summary
  --dry-run                   Print command chain without executing it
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

run_shell_cmd() {
  local command="$1"
  if [[ "$dry_run" -eq 1 ]]; then
    printf '[dry-run] %s\n' "$command"
    return 0
  fi
  bash -lc "$command"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --pilot-id)
      pilot_id="${2:-}"
      shift 2
      ;;
    --source-repo)
      source_repo="${2:-}"
      shift 2
      ;;
    --target-repo)
      target_repo="${2:-}"
      shift 2
      ;;
    --session-memory)
      session_memory_path="${2:-}"
      shift 2
      ;;
    --max-snapshots)
      max_snapshots="${2:-}"
      shift 2
      ;;
    --rollback-evidence-json-out)
      rollback_evidence_json_out="${2:-}"
      shift 2
      ;;
    --expected-rollback-pilot-prefix)
      expected_rollback_pilot_prefix="${2:-}"
      shift 2
      ;;
    --dry-run)
      dry_run=1
      shift
      ;;
    --require-green-status)
      require_green_status=1
      shift
      ;;
    --skip-restore)
      run_restore=0
      shift
      ;;
    --skip-canary-append)
      run_canary_append=0
      shift
      ;;
    --skip-blocker-snapshot)
      run_blocker_snapshot=0
      shift
      ;;
    --skip-doc-consistency)
      run_doc_consistency=0
      shift
      ;;
    --skip-schema-validation)
      run_schema_validation=0
      shift
      ;;
    --skip-status-summary)
      run_status_summary=0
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

strict_cmd='bash scripts/check_governance_guardrails.sh --enforce-single-writer --single-writer-capability game.command --emit-json artifacts/diagnostics/governance_guardrails_status.json'
rollback_cmd='bash scripts/check_governance_guardrails.sh --single-writer-capability game.command --emit-json artifacts/diagnostics/governance_guardrails_status.json'
collector_cmd='python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py'
collector_probe_cmd='python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py --json-out artifacts/diagnostics/composition_maelstrom_cp4a_collector_status_rollback_probe.tmp.json --markdown-out artifacts/diagnostics/composition_maelstrom_cp4a_collector_status_rollback_probe.tmp.md'

echo "[cp4a] strict baseline"
run_shell_cmd "$strict_cmd"

echo "[cp4a] rollback evidence capture"
run_cmd python3 scripts/governance/capture_promotion_rollback_evidence.py \
  --pilot-id "$pilot_id" \
  --source-repo "$source_repo" \
  --target-repo "$target_repo" \
  --json-out "$rollback_evidence_json_out" \
  --pre-check-cmd "$strict_cmd" \
  --rollback-cmd "$rollback_cmd" \
  --post-check-cmd "$collector_probe_cmd" \
  --apply

if [[ "$run_restore" -eq 1 ]]; then
  echo "[cp4a] rollback-window collector probe (non-canonical)"
  run_cmd python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py \
    --json-out artifacts/diagnostics/composition_maelstrom_cp4a_collector_status_rollback_probe.tmp.json \
    --markdown-out artifacts/diagnostics/composition_maelstrom_cp4a_collector_status_rollback_probe.tmp.md
else
  echo "[cp4a] collector refresh"
  run_cmd python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py
fi

if [[ "$run_restore" -eq 1 ]]; then
  echo "[cp4a] strict-state restore + collector refresh"
  run_shell_cmd "$strict_cmd"
  run_cmd python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py
fi

if [[ "$run_canary_append" -eq 1 ]]; then
  echo "[cp4a] append canary continuity snapshot"
  append_cmd=(python3 scripts/governance/append_composition_maelstrom_cp3_canary_status.py)
  if [[ -n "$max_snapshots" ]]; then
    append_cmd+=(--max-snapshots "$max_snapshots")
  fi
  run_cmd "${append_cmd[@]}"
fi

if [[ "$run_blocker_snapshot" -eq 1 ]]; then
  echo "[cp4a] build blocker snapshot"
  run_cmd python3 scripts/governance/build_composition_maelstrom_cp4a_blocker_snapshot.py
fi

if [[ "$run_doc_consistency" -eq 1 ]]; then
  echo "[cp4a] strict doc consistency"
  run_cmd python3 scripts/governance/check_composition_maelstrom_doc_consistency.py --strict
fi

echo "[cp4a] refresh delta artifact"
refresh_cmd=(
  python3 scripts/governance/run_cp4a_evidence_refresh_loop.py
  --iterations 1
  --sleep-sec 0
  --no-run
)
if [[ -n "$session_memory_path" ]]; then
  refresh_cmd+=(--session-memory-path "$session_memory_path")
fi
run_cmd "${refresh_cmd[@]}"

if [[ "$run_schema_validation" -eq 1 ]]; then
  echo "[cp4a] strict artifact schema validation"
  run_cmd python3 scripts/governance/validate_composition_maelstrom_artifact_schemas.py --strict
fi

if [[ "$run_status_summary" -eq 1 ]]; then
  echo "[cp4a] status summary"
  summary_cmd=(python3 scripts/governance/print_cp4a_status.py)
  if [[ "$require_green_status" -eq 1 ]]; then
    summary_cmd+=(--require-green)
    if [[ -n "$expected_rollback_pilot_prefix" ]]; then
      summary_cmd+=(--expected-rollback-pilot-prefix "$expected_rollback_pilot_prefix")
    fi
  fi
  run_cmd "${summary_cmd[@]}"
fi

echo "[cp4a] done"
