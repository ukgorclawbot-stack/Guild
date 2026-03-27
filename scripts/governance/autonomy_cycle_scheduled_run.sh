#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

merlin_base_url="http://localhost:8001"
merlin_api_key="merlin-secret-key"
no_auto_start_merlin=0
verify_read_only_branch=0
disable_metrics_on_merlin_start=0
fail_fast=0
queue_pressure_high_threshold="0.70"
queue_pressure_critical_threshold="0.85"
dry_run=0
max_log_mb=15
max_log_backups=6

usage() {
  cat <<'EOF'
Usage: bash scripts/governance/autonomy_cycle_scheduled_run.sh [options]

Options:
  -MerlinBaseUrl <url>               Merlin base URL (default: http://localhost:8001)
  -MerlinApiKey <key>                Merlin API key (default: merlin-secret-key)
  -NoAutoStartMerlin                 Disable auto-start behavior
  -VerifyReadOnlyBranch              Enable read-only branch check
  -DisableMetricsOnMerlinStart       Disable metrics on merlin start
  -FailFast                          Enable fail-fast mode
  -QueuePressureHighThreshold <0..1> High pressure threshold (default: 0.70)
  -QueuePressureCriticalThreshold <0..1> Critical threshold (default: 0.85)
  -DryRun                            Print command plan only
  -MaxLogMB <n>                      Rotate index log above n MB (default: 15)
  -MaxLogBackups <n>                 Keep n rotated backups (default: 6)
  -h | --help                        Show help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -MerlinBaseUrl|--merlin-base-url)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      merlin_base_url="$2"
      shift 2
      ;;
    -MerlinApiKey|--merlin-api-key)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      merlin_api_key="$2"
      shift 2
      ;;
    -NoAutoStartMerlin|--no-auto-start-merlin)
      no_auto_start_merlin=1
      shift
      ;;
    -VerifyReadOnlyBranch|--verify-read-only-branch)
      verify_read_only_branch=1
      shift
      ;;
    -DisableMetricsOnMerlinStart|--disable-metrics-on-merlin-start)
      disable_metrics_on_merlin_start=1
      shift
      ;;
    -FailFast|--fail-fast)
      fail_fast=1
      shift
      ;;
    -QueuePressureHighThreshold|--queue-pressure-high-threshold)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      queue_pressure_high_threshold="$2"
      shift 2
      ;;
    -QueuePressureCriticalThreshold|--queue-pressure-critical-threshold)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      queue_pressure_critical_threshold="$2"
      shift 2
      ;;
    -DryRun|--dry-run)
      dry_run=1
      shift
      ;;
    -MaxLogMB|--max-log-mb)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      max_log_mb="$2"
      shift 2
      ;;
    -MaxLogBackups|--max-log-backups)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      max_log_backups="$2"
      shift 2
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

if [[ "${max_log_mb}" -lt 1 ]]; then
  echo "error: MaxLogMB must be >= 1" >&2
  exit 2
fi
if [[ "${max_log_backups}" -lt 0 ]]; then
  echo "error: MaxLogBackups must be >= 0" >&2
  exit 2
fi
validate_threshold() {
  local value="$1"
  local label="$2"
  if ! awk -v v="${value}" 'BEGIN{exit(!(v+0==v && v>=0 && v<=1))}'; then
    echo "error: ${label} must be a float in [0,1]" >&2
    exit 2
  fi
}
validate_threshold "${queue_pressure_high_threshold}" "QueuePressureHighThreshold"
validate_threshold "${queue_pressure_critical_threshold}" "QueuePressureCriticalThreshold"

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

if ! python_host="$(resolve_python)"; then
  echo "error: No python host found (python3/python)." >&2
  exit 1
fi

cycle_script="${PROJECT_ROOT}/scripts/governance/run_autonomy_cycle.py"
if [[ ! -f "${cycle_script}" ]]; then
  echo "error: Missing script: ${cycle_script}" >&2
  exit 1
fi

args=(
  "scripts/governance/run_autonomy_cycle.py"
  "--repo-root" "${PROJECT_ROOT}"
  "--status-out" "artifacts/diagnostics/autonomy_cycle_status.json"
  "--escalation-out" "artifacts/guild/intake/autonomy_cycle_escalation_latest.json"
  "--merlin-base-url" "${merlin_base_url}"
  "--merlin-api-key" "${merlin_api_key}"
  "--queue-pressure-high-threshold" "${queue_pressure_high_threshold}"
  "--queue-pressure-critical-threshold" "${queue_pressure_critical_threshold}"
)
if [[ ${no_auto_start_merlin} -eq 0 ]]; then
  args+=("--auto-start-merlin")
fi
[[ ${verify_read_only_branch} -eq 1 ]] && args+=("--verify-read-only-branch")
[[ ${disable_metrics_on_merlin_start} -eq 1 ]] && args+=("--disable-metrics-on-merlin-start")
[[ ${fail_fast} -eq 1 ]] && args+=("--fail-fast")

display="${python_host} ${args[*]}"
if [[ ${dry_run} -eq 1 ]]; then
  echo "Dry-run: autonomy cycle scheduler command"
  echo "  ${display}"
  exit 0
fi

log_dir="${PROJECT_ROOT}/artifacts/automation"
mkdir -p "${log_dir}"
log_path="${log_dir}/autonomy_cycle_scheduler.log"
latest_nonzero_path="${log_dir}/autonomy_cycle_scheduler_latest_nonzero.json"
run_stamp="$(date +'%Y%m%d_%H%M%S')"
run_log_path="${log_dir}/autonomy_cycle_scheduler_${run_stamp}_$$.log"

rotate_log() {
  local path="$1"
  local max_mb="$2"
  local backups="$3"
  [[ -f "${path}" ]] || return 0
  local size_bytes max_bytes i
  size_bytes="$(wc -c <"${path}" 2>/dev/null || echo 0)"
  max_bytes=$((max_mb * 1024 * 1024))
  [[ "${size_bytes}" -lt "${max_bytes}" ]] && return 0
  if [[ "${backups}" -eq 0 ]]; then
    : >"${path}"
    return 0
  fi
  [[ -f "${path}.${backups}" ]] && rm -f "${path}.${backups}"
  for ((i=backups-1; i>=1; i--)); do
    [[ -f "${path}.${i}" ]] && mv -f "${path}.${i}" "${path}.$((i+1))"
  done
  mv -f "${path}" "${path}.1"
}

write_index_line() {
  printf '[%s] %s\n' "$(date '+%Y-%m-%dT%H:%M:%S')" "$1" >>"${log_path}"
}

rotate_log "${log_path}" "${max_log_mb}" "${max_log_backups}"
write_index_line "autonomy-cycle-scheduler start"
write_index_line "command: ${display}"
write_index_line "run_log: ${run_log_path}"

set +e
(
  cd "${PROJECT_ROOT}"
  "${python_host}" "${args[@]}"
) >"${run_log_path}" 2>&1
exit_code=$?
set -e

if [[ ${exit_code} -ne 0 ]]; then
  cat >"${latest_nonzero_path}" <<EOF
{
  "generatedUtc": "$(date -u +'%Y-%m-%dT%H:%M:%SZ')",
  "command": "${display}",
  "exitCode": ${exit_code},
  "runLog": "${run_log_path}"
}
EOF
  write_index_line "latest_nonzero_summary: ${latest_nonzero_path}"
fi

write_index_line "autonomy-cycle-scheduler done exit=${exit_code}"
exit "${exit_code}"
