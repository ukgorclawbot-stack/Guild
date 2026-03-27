#!/usr/bin/env bash
set -euo pipefail

dispatch_mode="auto"
start_host_if_missing=0
delegate_verify=0
iterations=1
sleep_sec=0
dry_run=0

usage() {
  cat <<'USAGE'
Usage:
  scripts/governance/cp6_orchestration_wave.sh [options]

Runs CP6 hybrid orchestration wave control loop:
1) refresh strict governance baseline
2) build CP6 dispatch manifest and per-repo prompt queue files
3) run dispatch control plane (file bus + optional API queue)
4) watch CP6 wave status board for iteration window
5) refresh CP6 collector

Options:
  --dispatch-mode <mode>        auto|filebus|api|hybrid (default: auto)
  --start-host-if-missing       Attempt to start local agent host if API mode needs it
  --delegate-verify             Delegate verifyCommands in API-dispatched work packets
  --iterations <n>              Status watch iterations (default: 1)
  --sleep-sec <n>               Sleep seconds between iterations (default: 0)
  --dry-run                     Preview command chain without writes
  -h, --help                    Show help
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
    --dispatch-mode)
      dispatch_mode="${2:-}"
      shift 2
      ;;
    --start-host-if-missing)
      start_host_if_missing=1
      shift
      ;;
    --delegate-verify)
      delegate_verify=1
      shift
      ;;
    --iterations)
      iterations="${2:-}"
      shift 2
      ;;
    --sleep-sec)
      sleep_sec="${2:-}"
      shift 2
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

echo "[cp6-wave] strict governance baseline"
run_cmd bash scripts/check_governance_guardrails.sh \
  --enforce-single-writer \
  --single-writer-capability game.command \
  --emit-json artifacts/diagnostics/governance_guardrails_status.json

echo "[cp6-wave] build dispatch manifest"
run_cmd python3 scripts/governance/build_cp6_dispatch_manifest.py

echo "[cp6-wave] dispatch control plane"
dispatch_cmd=(
  python3 scripts/governance/cp6_dispatch_control_plane.py
  --dispatch-mode "$dispatch_mode"
  --update-manifest
)
if [[ "$start_host_if_missing" -eq 1 ]]; then
  dispatch_cmd+=(--start-host-if-missing)
fi
if [[ "$delegate_verify" -eq 1 ]]; then
  dispatch_cmd+=(--delegate-verify)
fi
if [[ "$dry_run" -eq 1 ]]; then
  dispatch_cmd+=(--dry-run)
fi
run_cmd "${dispatch_cmd[@]}"

echo "[cp6-wave] watch status"
watch_cmd=(
  python3 scripts/governance/watch_cp6_wave_status.py
  --iterations "$iterations"
  --sleep-sec "$sleep_sec"
  --with-packet-status
)
if [[ "$dry_run" -eq 1 ]]; then
  watch_cmd+=(--no-run-collector)
fi
run_cmd "${watch_cmd[@]}"

echo "[cp6-wave] final collector refresh"
run_cmd python3 scripts/governance/collect_composition_maelstrom_cp6_status.py

echo "[cp6-wave] done"
