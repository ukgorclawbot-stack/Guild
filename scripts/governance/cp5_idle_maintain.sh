#!/usr/bin/env bash
set -euo pipefail

iterations=1
sleep_sec=0
active_refresh=0
pilot_id="chimera_v2_cp5_rehearsal"
source_repo="AaroneousAutomationSuite"
target_repo="Maelstrom"
run_strict_baseline=1
dry_run=0
require_green_status=0

usage() {
  cat <<'USAGE'
Usage:
  scripts/governance/cp5_idle_maintain.sh [options]

Runs low-risk CP5 continuity maintenance between directed prompts:
1) strict baseline (optional)
2) CP4-A + CP5 collector refresh
3) lifecycle + alias refresh
4) optional rollback evidence refresh (active mode)
5) one-screen CP5 status print

Options:
  --iterations <n>            Maintenance loop iterations (default: 1)
  --sleep-sec <n>             Sleep seconds between loop iterations (default: 0)
  --active-refresh            Capture rollback evidence each iteration
  --pilot-id <id>             Rollback evidence pilot id (default: chimera_v2_cp5_rehearsal)
  --source-repo <name>        Source repo label (default: AaroneousAutomationSuite)
  --target-repo <name>        Target repo label (default: Maelstrom)
  --skip-strict-baseline      Skip strict single-writer baseline refresh
  --require-green-status      Fail when CP5 summary is not GREEN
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
    --skip-strict-baseline)
      run_strict_baseline=0
      shift
      ;;
    --require-green-status)
      require_green_status=1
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

if [[ "$run_strict_baseline" -eq 1 ]]; then
  echo "[cp5-idle] strict baseline"
  run_cmd bash scripts/check_governance_guardrails.sh \
    --enforce-single-writer \
    --single-writer-capability game.command \
    --emit-json artifacts/diagnostics/governance_guardrails_status.json
fi

for ((i = 1; i <= iterations; i++)); do
  echo "[cp5-idle] iteration ${i}/${iterations}"

  echo "[cp5-idle] collector refresh"
  run_cmd python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py
  run_cmd python3 scripts/governance/collect_composition_maelstrom_cp5_status.py

  echo "[cp5-idle] lifecycle and alias refresh"
  run_cmd python3 scripts/governance/evaluate_component_lifecycle.py
  run_cmd python3 scripts/governance/evaluate_alias_retirement_readiness.py

  if [[ "$active_refresh" -eq 1 ]]; then
    echo "[cp5-idle] rollback evidence refresh"
    run_cmd python3 scripts/governance/capture_promotion_rollback_evidence.py \
      --pilot-id "$pilot_id" \
      --source-repo "$source_repo" \
      --target-repo "$target_repo" \
      --pre-check-cmd "bash scripts/check_governance_guardrails.sh --enforce-single-writer --single-writer-capability game.command --emit-json artifacts/diagnostics/governance_guardrails_status.json" \
      --rollback-cmd "bash scripts/check_governance_guardrails.sh --single-writer-capability game.command --emit-json artifacts/diagnostics/governance_guardrails_status.json" \
      --post-check-cmd "bash scripts/check_governance_guardrails.sh --enforce-single-writer --single-writer-capability game.command --emit-json artifacts/diagnostics/governance_guardrails_status.json" \
      --post-check-cmd "python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py" \
      --post-check-cmd "python3 scripts/governance/collect_composition_maelstrom_cp5_status.py" \
      --apply
  fi

  echo "[cp5-idle] status summary"
  summary_cmd=(python3 scripts/governance/print_cp5_status.py)
  if [[ "$require_green_status" -eq 1 ]]; then
    summary_cmd+=(--require-green)
  fi
  run_cmd "${summary_cmd[@]}"

  if [[ "$i" -lt "$iterations" && "$sleep_sec" -gt 0 ]]; then
    echo "[cp5-idle] sleeping ${sleep_sec}s"
    run_cmd sleep "$sleep_sec"
  fi
done

echo "[cp5-idle] done"
