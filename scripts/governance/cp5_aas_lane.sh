#!/usr/bin/env bash
set -euo pipefail

pilot_id="chimera_v2_cp5_rehearsal"
source_repo="AaroneousAutomationSuite"
target_repo="Maelstrom"
run_restore=1
run_lifecycle=1
run_alias=1
run_status_summary=1

usage() {
  cat <<'USAGE'
Usage:
  scripts/governance/cp5_aas_lane.sh [options]

Runs the CP5 AAS lane command chain:
1) strict single-writer governance baseline
2) rollback evidence capture (apply) with CP4A + CP5 post-checks
3) strict-state restore + CP4A/CP5 collector refresh
4) lifecycle and alias readiness refresh
5) optional one-screen CP5 status summary

Options:
  --pilot-id <id>             Rollback evidence pilot id (default: chimera_v2_cp5_rehearsal)
  --source-repo <name>        Source repo label (default: AaroneousAutomationSuite)
  --target-repo <name>        Target repo label (default: Maelstrom)
  --skip-restore              Skip strict restore command after rollback drill
  --skip-lifecycle            Skip component lifecycle evaluation refresh
  --skip-alias                Skip alias retirement evaluation refresh
  --skip-status-summary       Skip CP5 one-screen status summary
USAGE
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
    --skip-restore)
      run_restore=0
      shift
      ;;
    --skip-lifecycle)
      run_lifecycle=0
      shift
      ;;
    --skip-alias)
      run_alias=0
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
cp4a_collector_cmd='python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py'
cp5_collector_cmd='python3 scripts/governance/collect_composition_maelstrom_cp5_status.py'

echo "[cp5] strict baseline"
eval "$strict_cmd"

echo "[cp5] rollback evidence capture"
python3 scripts/governance/capture_promotion_rollback_evidence.py \
  --pilot-id "$pilot_id" \
  --source-repo "$source_repo" \
  --target-repo "$target_repo" \
  --pre-check-cmd "$strict_cmd" \
  --rollback-cmd "$rollback_cmd" \
  --post-check-cmd "$strict_cmd" \
  --post-check-cmd "$cp4a_collector_cmd" \
  --post-check-cmd "$cp5_collector_cmd" \
  --apply

echo "[cp5] collector refresh"
python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py
python3 scripts/governance/collect_composition_maelstrom_cp5_status.py

if [[ "$run_restore" -eq 1 ]]; then
  echo "[cp5] strict-state restore + collector refresh"
  eval "$strict_cmd"
  python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py
  python3 scripts/governance/collect_composition_maelstrom_cp5_status.py
fi

if [[ "$run_lifecycle" -eq 1 ]]; then
  echo "[cp5] lifecycle posture refresh"
  python3 scripts/governance/evaluate_component_lifecycle.py
fi

if [[ "$run_alias" -eq 1 ]]; then
  echo "[cp5] alias retirement readiness refresh"
  python3 scripts/governance/evaluate_alias_retirement_readiness.py
fi

echo "[cp5] final collector refresh"
python3 scripts/governance/collect_composition_maelstrom_cp5_status.py

if [[ "$run_status_summary" -eq 1 ]]; then
  echo "[cp5] status summary"
  python3 scripts/governance/print_cp5_status.py
fi

echo "[cp5] done"
