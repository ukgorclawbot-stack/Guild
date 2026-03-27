#!/usr/bin/env bash
set -euo pipefail

profile="steady"
iterations=1
sleep_sec=0

cp5_mode_override=""
cp6_mode_override=""
cp5_active_refresh_override=""
cp5_require_green_override=""
cp6_dispatch_mode_override=""
cp6_start_host_override=""
cp6_delegate_verify_override=""
cp6_watch_iterations_override=""
cp6_watch_sleep_sec_override=""
cp6_watch_no_run_collector_override=""
cp6_strict_before_collector_override=""
post_verify_override=""
strict_baseline_override=""

continue_on_error=0
dry_run=0
print_plan=0

cp5_mode="idle"
cp6_mode="wave"
cp5_active_refresh=0
cp5_require_green_status=1
cp6_dispatch_mode="auto"
cp6_start_host_if_missing=1
cp6_delegate_verify=0
cp6_watch_iterations=1
cp6_watch_sleep_sec=0
cp6_watch_no_run_collector=0
cp6_strict_before_collector=1
post_verify=1
strict_baseline=1

usage() {
  cat <<'USAGE'
Usage:
  scripts/governance/cp56_flex_loop.sh [options]

Runs a flexible CP5+CP6 maintenance loop with profile presets and override flags.

Profiles:
  steady         Balanced default: CP5 idle + CP6 wave
  aggressive     CP5 lane-chain + CP6 wave with verify delegation
  observe        Status-first posture: CP5 summary + CP6 watch loop
  cp5-guard      CP5-only guard cadence
  cp6-pulse      CP6 wave cadence + CP5 status summary
  dispatch-only  CP6 manifest+dispatch only (no watcher)

Options:
  --profile <name>               Preset profile (default: steady)
  --iterations <n>               Loop iterations (default: 1)
  --sleep-sec <n>                Sleep between loop iterations (default: 0)

  --cp5-mode <mode>              lane|idle|summary|skip
  --cp6-mode <mode>              wave|dispatch|watch|collector|summary|skip

  --cp5-active-refresh           Enable CP5 rollback evidence refresh (idle mode)
  --no-cp5-active-refresh        Disable CP5 rollback evidence refresh
  --cp5-require-green-status     Fail-closed CP5 summary checks
  --no-cp5-require-green-status  Disable fail-closed CP5 status checks

  --cp6-dispatch-mode <mode>     auto|filebus|api|hybrid (default by profile)
  --start-host-if-missing        Start local host when API dispatch needs it
  --no-start-host-if-missing     Never auto-start local host
  --cp6-delegate-verify          Delegate verify commands in API dispatch
  --no-cp6-delegate-verify       Disable verify delegation
  --cp6-watch-iterations <n>     Watch iterations when cp6 mode uses watcher
  --cp6-watch-sleep-sec <n>      Sleep seconds for cp6 watcher
  --cp6-watch-no-run-collector   Watcher skips collector invocation
  --no-cp6-watch-no-run-collector
                                  Watcher runs collector each iteration
  --cp6-strict-before-collector  Run strict governance refresh before CP6 collector
  --no-cp6-strict-before-collector
                                 Skip strict refresh before CP6 collector

  --skip-post-verify             Skip post-step CP5/CP6 summary checks
  --strict-baseline              Enforce strict single-writer baseline before loop
  --skip-strict-baseline         Skip strict baseline refresh
  --continue-on-error            Continue loop even if a step fails
  --print-plan                   Print effective resolved plan before run
  --dry-run                      Print command chain without executing it
  -h, --help                     Show help
USAGE
}

is_non_negative_int() {
  [[ "$1" =~ ^[0-9]+$ ]]
}

apply_profile() {
  local selected="$1"
  case "$selected" in
    steady)
      cp5_mode="idle"
      cp6_mode="wave"
      cp5_active_refresh=0
      cp5_require_green_status=1
      cp6_dispatch_mode="auto"
      cp6_start_host_if_missing=1
      cp6_delegate_verify=0
      cp6_watch_iterations=1
      cp6_watch_sleep_sec=0
      cp6_watch_no_run_collector=0
      cp6_strict_before_collector=1
      post_verify=1
      strict_baseline=1
      ;;
    aggressive)
      cp5_mode="lane"
      cp6_mode="wave"
      cp5_active_refresh=1
      cp5_require_green_status=1
      cp6_dispatch_mode="auto"
      cp6_start_host_if_missing=1
      cp6_delegate_verify=1
      cp6_watch_iterations=1
      cp6_watch_sleep_sec=0
      cp6_watch_no_run_collector=0
      cp6_strict_before_collector=1
      post_verify=1
      strict_baseline=1
      ;;
    observe)
      cp5_mode="summary"
      cp6_mode="watch"
      cp5_active_refresh=0
      cp5_require_green_status=1
      cp6_dispatch_mode="auto"
      cp6_start_host_if_missing=0
      cp6_delegate_verify=0
      cp6_watch_iterations=2
      cp6_watch_sleep_sec=15
      cp6_watch_no_run_collector=0
      cp6_strict_before_collector=1
      post_verify=1
      strict_baseline=1
      ;;
    cp5-guard)
      cp5_mode="idle"
      cp6_mode="skip"
      cp5_active_refresh=0
      cp5_require_green_status=1
      cp6_dispatch_mode="auto"
      cp6_start_host_if_missing=0
      cp6_delegate_verify=0
      cp6_watch_iterations=1
      cp6_watch_sleep_sec=0
      cp6_watch_no_run_collector=0
      cp6_strict_before_collector=1
      post_verify=1
      strict_baseline=1
      ;;
    cp6-pulse)
      cp5_mode="summary"
      cp6_mode="wave"
      cp5_active_refresh=0
      cp5_require_green_status=1
      cp6_dispatch_mode="auto"
      cp6_start_host_if_missing=1
      cp6_delegate_verify=0
      cp6_watch_iterations=1
      cp6_watch_sleep_sec=0
      cp6_watch_no_run_collector=0
      cp6_strict_before_collector=1
      post_verify=1
      strict_baseline=1
      ;;
    dispatch-only)
      cp5_mode="skip"
      cp6_mode="dispatch"
      cp5_active_refresh=0
      cp5_require_green_status=0
      cp6_dispatch_mode="auto"
      cp6_start_host_if_missing=1
      cp6_delegate_verify=0
      cp6_watch_iterations=1
      cp6_watch_sleep_sec=0
      cp6_watch_no_run_collector=0
      cp6_strict_before_collector=0
      post_verify=0
      strict_baseline=0
      ;;
    *)
      echo "error: unknown profile: ${selected}" >&2
      usage >&2
      exit 1
      ;;
  esac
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

run_step() {
  local label="$1"
  shift
  echo "[cp56-flex] ${label}"

  if [[ "$continue_on_error" -eq 1 ]]; then
    set +e
    run_cmd "$@"
    local rc=$?
    set -e
    if [[ "$rc" -ne 0 ]]; then
      echo "[cp56-flex][warn] step failed (exit ${rc}): ${label}" >&2
    fi
    return 0
  fi

  run_cmd "$@"
}

run_cp5_flow() {
  case "$cp5_mode" in
    lane)
      run_step "cp5 lane chain" bash scripts/governance/cp5_aas_lane.sh
      if [[ "$cp5_require_green_status" -eq 1 ]]; then
        run_step "cp5 fail-closed status" python3 scripts/governance/print_cp5_status.py --require-green
      fi
      ;;
    idle)
      local cmd=(bash scripts/governance/cp5_idle_maintain.sh --iterations 1 --sleep-sec 0)
      if [[ "$cp5_active_refresh" -eq 1 ]]; then
        cmd+=(--active-refresh)
      fi
      if [[ "$cp5_require_green_status" -eq 1 ]]; then
        cmd+=(--require-green-status)
      fi
      run_step "cp5 idle maintenance" "${cmd[@]}"
      ;;
    summary)
      local cmd=(python3 scripts/governance/print_cp5_status.py)
      if [[ "$cp5_require_green_status" -eq 1 ]]; then
        cmd+=(--require-green)
      fi
      run_step "cp5 status summary" "${cmd[@]}"
      ;;
    skip)
      echo "[cp56-flex] cp5 flow skipped"
      ;;
    *)
      echo "error: invalid cp5 mode: ${cp5_mode}" >&2
      exit 1
      ;;
  esac
}

run_cp6_flow() {
  case "$cp6_mode" in
    wave)
      local cmd=(
        bash scripts/governance/cp6_orchestration_wave.sh
        --dispatch-mode "$cp6_dispatch_mode"
        --iterations "$cp6_watch_iterations"
        --sleep-sec "$cp6_watch_sleep_sec"
      )
      if [[ "$cp6_start_host_if_missing" -eq 1 ]]; then
        cmd+=(--start-host-if-missing)
      fi
      if [[ "$cp6_delegate_verify" -eq 1 ]]; then
        cmd+=(--delegate-verify)
      fi
      run_step "cp6 orchestration wave" "${cmd[@]}"
      ;;
    dispatch)
      run_step "cp6 dispatch manifest" python3 scripts/governance/build_cp6_dispatch_manifest.py
      local cmd=(
        python3 scripts/governance/cp6_dispatch_control_plane.py
        --dispatch-mode "$cp6_dispatch_mode"
        --update-manifest
      )
      if [[ "$cp6_start_host_if_missing" -eq 1 ]]; then
        cmd+=(--start-host-if-missing)
      fi
      if [[ "$cp6_delegate_verify" -eq 1 ]]; then
        cmd+=(--delegate-verify)
      fi
      run_step "cp6 dispatch control plane" "${cmd[@]}"
      ;;
    watch)
      local cmd=(
        python3 scripts/governance/watch_cp6_wave_status.py
        --iterations "$cp6_watch_iterations"
        --sleep-sec "$cp6_watch_sleep_sec"
        --with-packet-status
      )
      if [[ "$cp6_watch_no_run_collector" -eq 1 ]]; then
        cmd+=(--no-run-collector)
      fi
      if [[ "$cp6_strict_before_collector" -eq 0 ]]; then
        cmd+=(--no-strict-before-collector)
      fi
      run_step "cp6 wave watch" "${cmd[@]}"
      ;;
    collector)
      run_cp6_collector_refresh
      ;;
    summary)
      run_cp6_collector_refresh
      run_step "cp6 wave snapshot" \
        python3 scripts/governance/watch_cp6_wave_status.py --iterations 1 --sleep-sec 0 --with-packet-status --no-run-collector
      ;;
    skip)
      echo "[cp56-flex] cp6 flow skipped"
      ;;
    *)
      echo "error: invalid cp6 mode: ${cp6_mode}" >&2
      exit 1
      ;;
  esac
}

run_cp6_collector_refresh() {
  if [[ "$cp6_strict_before_collector" -eq 1 ]]; then
    run_step "cp6 strict refresh before collector" \
      bash scripts/check_governance_guardrails.sh \
      --enforce-single-writer \
      --single-writer-capability game.command \
      --emit-json artifacts/diagnostics/governance_guardrails_status.json
  fi

  run_step "cp6 collector refresh" python3 scripts/governance/collect_composition_maelstrom_cp6_status.py
}

run_post_verify() {
  if [[ "$post_verify" -ne 1 ]]; then
    echo "[cp56-flex] post-verify skipped"
    return
  fi

  if [[ "$cp5_mode" != "skip" ]]; then
    local cp5_cmd=(python3 scripts/governance/print_cp5_status.py)
    if [[ "$cp5_require_green_status" -eq 1 ]]; then
      cp5_cmd+=(--require-green)
    fi
    run_step "post-verify cp5 status" "${cp5_cmd[@]}"
  fi

  if [[ "$cp6_mode" != "skip" ]]; then
    run_cp6_collector_refresh
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --profile)
      profile="${2:-}"
      shift 2
      ;;
    --iterations)
      iterations="${2:-}"
      shift 2
      ;;
    --sleep-sec)
      sleep_sec="${2:-}"
      shift 2
      ;;
    --cp5-mode)
      cp5_mode_override="${2:-}"
      shift 2
      ;;
    --cp6-mode)
      cp6_mode_override="${2:-}"
      shift 2
      ;;
    --cp5-active-refresh)
      cp5_active_refresh_override="1"
      shift
      ;;
    --no-cp5-active-refresh)
      cp5_active_refresh_override="0"
      shift
      ;;
    --cp5-require-green-status)
      cp5_require_green_override="1"
      shift
      ;;
    --no-cp5-require-green-status)
      cp5_require_green_override="0"
      shift
      ;;
    --cp6-dispatch-mode)
      cp6_dispatch_mode_override="${2:-}"
      shift 2
      ;;
    --start-host-if-missing)
      cp6_start_host_override="1"
      shift
      ;;
    --no-start-host-if-missing)
      cp6_start_host_override="0"
      shift
      ;;
    --cp6-delegate-verify)
      cp6_delegate_verify_override="1"
      shift
      ;;
    --no-cp6-delegate-verify)
      cp6_delegate_verify_override="0"
      shift
      ;;
    --cp6-watch-iterations)
      cp6_watch_iterations_override="${2:-}"
      shift 2
      ;;
    --cp6-watch-sleep-sec)
      cp6_watch_sleep_sec_override="${2:-}"
      shift 2
      ;;
    --cp6-watch-no-run-collector)
      cp6_watch_no_run_collector_override="1"
      shift
      ;;
    --no-cp6-watch-no-run-collector)
      cp6_watch_no_run_collector_override="0"
      shift
      ;;
    --cp6-strict-before-collector)
      cp6_strict_before_collector_override="1"
      shift
      ;;
    --no-cp6-strict-before-collector)
      cp6_strict_before_collector_override="0"
      shift
      ;;
    --skip-post-verify)
      post_verify_override="0"
      shift
      ;;
    --strict-baseline)
      strict_baseline_override="1"
      shift
      ;;
    --skip-strict-baseline)
      strict_baseline_override="0"
      shift
      ;;
    --continue-on-error)
      continue_on_error=1
      shift
      ;;
    --print-plan)
      print_plan=1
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

if ! is_non_negative_int "$iterations" || [[ "$iterations" -lt 1 ]]; then
  echo "error: --iterations must be an integer >= 1" >&2
  exit 1
fi
if ! is_non_negative_int "$sleep_sec"; then
  echo "error: --sleep-sec must be an integer >= 0" >&2
  exit 1
fi

apply_profile "$profile"

if [[ -n "$cp5_mode_override" ]]; then
  cp5_mode="$cp5_mode_override"
fi
if [[ -n "$cp6_mode_override" ]]; then
  cp6_mode="$cp6_mode_override"
fi
if [[ -n "$cp5_active_refresh_override" ]]; then
  cp5_active_refresh="$cp5_active_refresh_override"
fi
if [[ -n "$cp5_require_green_override" ]]; then
  cp5_require_green_status="$cp5_require_green_override"
fi
if [[ -n "$cp6_dispatch_mode_override" ]]; then
  cp6_dispatch_mode="$cp6_dispatch_mode_override"
fi
if [[ -n "$cp6_start_host_override" ]]; then
  cp6_start_host_if_missing="$cp6_start_host_override"
fi
if [[ -n "$cp6_delegate_verify_override" ]]; then
  cp6_delegate_verify="$cp6_delegate_verify_override"
fi
if [[ -n "$cp6_watch_iterations_override" ]]; then
  cp6_watch_iterations="$cp6_watch_iterations_override"
fi
if [[ -n "$cp6_watch_sleep_sec_override" ]]; then
  cp6_watch_sleep_sec="$cp6_watch_sleep_sec_override"
fi
if [[ -n "$cp6_watch_no_run_collector_override" ]]; then
  cp6_watch_no_run_collector="$cp6_watch_no_run_collector_override"
fi
if [[ -n "$cp6_strict_before_collector_override" ]]; then
  cp6_strict_before_collector="$cp6_strict_before_collector_override"
fi
if [[ -n "$post_verify_override" ]]; then
  post_verify="$post_verify_override"
fi
if [[ -n "$strict_baseline_override" ]]; then
  strict_baseline="$strict_baseline_override"
fi

if ! is_non_negative_int "$cp6_watch_iterations" || [[ "$cp6_watch_iterations" -lt 1 ]]; then
  echo "error: --cp6-watch-iterations must be an integer >= 1" >&2
  exit 1
fi
if ! is_non_negative_int "$cp6_watch_sleep_sec"; then
  echo "error: --cp6-watch-sleep-sec must be an integer >= 0" >&2
  exit 1
fi

case "$cp5_mode" in
  lane|idle|summary|skip) ;;
  *)
    echo "error: --cp5-mode must be lane|idle|summary|skip" >&2
    exit 1
    ;;
esac

case "$cp6_mode" in
  wave|dispatch|watch|collector|summary|skip) ;;
  *)
    echo "error: --cp6-mode must be wave|dispatch|watch|collector|summary|skip" >&2
    exit 1
    ;;
esac

case "$cp6_dispatch_mode" in
  auto|filebus|api|hybrid) ;;
  *)
    echo "error: --cp6-dispatch-mode must be auto|filebus|api|hybrid" >&2
    exit 1
    ;;
esac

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

if [[ "$print_plan" -eq 1 ]]; then
  cat <<PLAN
[cp56-flex] effective plan
  profile=${profile}
  iterations=${iterations}
  sleep_sec=${sleep_sec}
  cp5_mode=${cp5_mode}
  cp5_active_refresh=${cp5_active_refresh}
  cp5_require_green_status=${cp5_require_green_status}
  cp6_mode=${cp6_mode}
  cp6_dispatch_mode=${cp6_dispatch_mode}
  cp6_start_host_if_missing=${cp6_start_host_if_missing}
  cp6_delegate_verify=${cp6_delegate_verify}
  cp6_watch_iterations=${cp6_watch_iterations}
  cp6_watch_sleep_sec=${cp6_watch_sleep_sec}
  cp6_watch_no_run_collector=${cp6_watch_no_run_collector}
  cp6_strict_before_collector=${cp6_strict_before_collector}
  post_verify=${post_verify}
  strict_baseline=${strict_baseline}
  continue_on_error=${continue_on_error}
  dry_run=${dry_run}
PLAN
fi

if [[ "$strict_baseline" -eq 1 ]]; then
  run_step "strict governance baseline" \
    bash scripts/check_governance_guardrails.sh \
    --enforce-single-writer \
    --single-writer-capability game.command \
    --emit-json artifacts/diagnostics/governance_guardrails_status.json
fi

for ((i = 1; i <= iterations; i++)); do
  echo "[cp56-flex] iteration ${i}/${iterations}"
  run_cp5_flow
  run_cp6_flow
  run_post_verify

  if [[ "$i" -lt "$iterations" && "$sleep_sec" -gt 0 ]]; then
    run_step "loop sleep" sleep "$sleep_sec"
  fi
done

echo "[cp56-flex] done"
