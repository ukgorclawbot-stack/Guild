#!/usr/bin/env bash
set -euo pipefail

profiles_csv="steady,observe,cp6-pulse"
iterations_per_profile=1
sleep_sec=0

dispatch_mode_override=""
cp5_mode_override=""
cp6_mode_override=""
cp5_active_refresh_override=""
cp5_require_green_override=""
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

usage() {
  cat <<'USAGE'
Usage:
  scripts/governance/cp56_flex_matrix.sh [options]

Runs multiple CP5+CP6 automation profiles in sequence.

Options:
  --profiles <csv>                 Comma-separated profile list
                                   (default: steady,observe,cp6-pulse)
  --iterations-per-profile <n>     Loop iterations passed to each profile (default: 1)
  --sleep-sec <n>                  Sleep seconds between profiles (default: 0)

  Forwarded overrides for each profile:
    --dispatch-mode <mode>         auto|filebus|api|hybrid
    --cp5-mode <mode>              lane|idle|summary|skip
    --cp6-mode <mode>              wave|dispatch|watch|collector|summary|skip
    --cp5-active-refresh / --no-cp5-active-refresh
    --cp5-require-green-status / --no-cp5-require-green-status
    --start-host-if-missing / --no-start-host-if-missing
    --cp6-delegate-verify / --no-cp6-delegate-verify
    --cp6-watch-iterations <n>
    --cp6-watch-sleep-sec <n>
    --cp6-watch-no-run-collector / --no-cp6-watch-no-run-collector
    --cp6-strict-before-collector / --no-cp6-strict-before-collector
    --skip-post-verify
    --strict-baseline / --skip-strict-baseline

  Matrix behavior:
    --continue-on-error            Continue to next profile if one fails
    --print-plan                   Print resolved matrix plan
    --dry-run                      Print command chain without executing it
    -h, --help                     Show help
USAGE
}

is_non_negative_int() {
  [[ "$1" =~ ^[0-9]+$ ]]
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

run_profile_cmd() {
  local label="$1"
  shift
  echo "[cp56-matrix] ${label}"

  if [[ "$continue_on_error" -eq 1 ]]; then
    set +e
    run_cmd "$@"
    local rc=$?
    set -e
    if [[ "$rc" -ne 0 ]]; then
      echo "[cp56-matrix][warn] profile failed (exit ${rc}): ${label}" >&2
    fi
    return 0
  fi

  run_cmd "$@"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --profiles)
      profiles_csv="${2:-}"
      shift 2
      ;;
    --iterations-per-profile)
      iterations_per_profile="${2:-}"
      shift 2
      ;;
    --sleep-sec)
      sleep_sec="${2:-}"
      shift 2
      ;;
    --dispatch-mode)
      dispatch_mode_override="${2:-}"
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

if ! is_non_negative_int "$iterations_per_profile" || [[ "$iterations_per_profile" -lt 1 ]]; then
  echo "error: --iterations-per-profile must be an integer >= 1" >&2
  exit 1
fi
if ! is_non_negative_int "$sleep_sec"; then
  echo "error: --sleep-sec must be an integer >= 0" >&2
  exit 1
fi

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$repo_root" ]]; then
  echo "error: run inside a git repository" >&2
  exit 1
fi
cd "$repo_root"

IFS=',' read -r -a raw_profiles <<<"$profiles_csv"
profiles=()
for raw in "${raw_profiles[@]}"; do
  trimmed="$(printf '%s' "$raw" | tr -d '[:space:]')"
  if [[ -n "$trimmed" ]]; then
    profiles+=("$trimmed")
  fi
done

if [[ "${#profiles[@]}" -eq 0 ]]; then
  echo "error: --profiles must include at least one profile" >&2
  exit 1
fi

if [[ "$print_plan" -eq 1 ]]; then
  echo "[cp56-matrix] effective plan"
  echo "  profiles=${profiles[*]}"
  echo "  iterations_per_profile=${iterations_per_profile}"
  echo "  sleep_sec=${sleep_sec}"
  echo "  continue_on_error=${continue_on_error}"
  echo "  dry_run=${dry_run}"
fi

for ((idx = 0; idx < ${#profiles[@]}; idx++)); do
  profile="${profiles[$idx]}"

  cmd=(
    bash scripts/governance/cp56_flex_loop.sh
    --profile "$profile"
    --iterations "$iterations_per_profile"
    --sleep-sec 0
  )

  if [[ -n "$dispatch_mode_override" ]]; then
    cmd+=(--cp6-dispatch-mode "$dispatch_mode_override")
  fi
  if [[ -n "$cp5_mode_override" ]]; then
    cmd+=(--cp5-mode "$cp5_mode_override")
  fi
  if [[ -n "$cp6_mode_override" ]]; then
    cmd+=(--cp6-mode "$cp6_mode_override")
  fi
  if [[ -n "$cp5_active_refresh_override" ]]; then
    if [[ "$cp5_active_refresh_override" == "1" ]]; then
      cmd+=(--cp5-active-refresh)
    else
      cmd+=(--no-cp5-active-refresh)
    fi
  fi
  if [[ -n "$cp5_require_green_override" ]]; then
    if [[ "$cp5_require_green_override" == "1" ]]; then
      cmd+=(--cp5-require-green-status)
    else
      cmd+=(--no-cp5-require-green-status)
    fi
  fi
  if [[ -n "$cp6_start_host_override" ]]; then
    if [[ "$cp6_start_host_override" == "1" ]]; then
      cmd+=(--start-host-if-missing)
    else
      cmd+=(--no-start-host-if-missing)
    fi
  fi
  if [[ -n "$cp6_delegate_verify_override" ]]; then
    if [[ "$cp6_delegate_verify_override" == "1" ]]; then
      cmd+=(--cp6-delegate-verify)
    else
      cmd+=(--no-cp6-delegate-verify)
    fi
  fi
  if [[ -n "$cp6_watch_iterations_override" ]]; then
    cmd+=(--cp6-watch-iterations "$cp6_watch_iterations_override")
  fi
  if [[ -n "$cp6_watch_sleep_sec_override" ]]; then
    cmd+=(--cp6-watch-sleep-sec "$cp6_watch_sleep_sec_override")
  fi
  if [[ -n "$cp6_watch_no_run_collector_override" ]]; then
    if [[ "$cp6_watch_no_run_collector_override" == "1" ]]; then
      cmd+=(--cp6-watch-no-run-collector)
    else
      cmd+=(--no-cp6-watch-no-run-collector)
    fi
  fi
  if [[ -n "$cp6_strict_before_collector_override" ]]; then
    if [[ "$cp6_strict_before_collector_override" == "1" ]]; then
      cmd+=(--cp6-strict-before-collector)
    else
      cmd+=(--no-cp6-strict-before-collector)
    fi
  fi
  if [[ -n "$post_verify_override" ]]; then
    if [[ "$post_verify_override" == "0" ]]; then
      cmd+=(--skip-post-verify)
    fi
  fi
  if [[ -n "$strict_baseline_override" ]]; then
    if [[ "$strict_baseline_override" == "1" ]]; then
      cmd+=(--strict-baseline)
    else
      cmd+=(--skip-strict-baseline)
    fi
  fi
  if [[ "$continue_on_error" -eq 1 ]]; then
    cmd+=(--continue-on-error)
  fi
  if [[ "$print_plan" -eq 1 ]]; then
    cmd+=(--print-plan)
  fi
  if [[ "$dry_run" -eq 1 ]]; then
    cmd+=(--dry-run)
  fi

  run_profile_cmd "profile ${profile} ($((idx + 1))/${#profiles[@]})" "${cmd[@]}"

  if [[ "$idx" -lt $((${#profiles[@]} - 1)) && "$sleep_sec" -gt 0 ]]; then
    run_profile_cmd "inter-profile sleep" sleep "$sleep_sec"
  fi
done

echo "[cp56-matrix] done"
