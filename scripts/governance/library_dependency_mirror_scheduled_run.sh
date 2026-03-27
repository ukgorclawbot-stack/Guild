#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

db_write_mode="auto"
dry_run=0
max_log_mb=10
max_log_backups=5

usage() {
  cat <<'EOF'
Usage: bash scripts/governance/library_dependency_mirror_scheduled_run.sh [options]

Options:
  -DbWriteMode <auto|always|never>   DB write mode (default: auto)
  -DryRun                             Add --dry-run to mirror build command
  -MaxLogMB <n>                       Rotate index log above n MB (default: 10)
  -MaxLogBackups <n>                  Keep n rotated backups (default: 5)
  -h | --help                         Show help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -DbWriteMode|--db-write-mode)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      db_write_mode="$2"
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

case "${db_write_mode}" in
  auto|always|never) ;;
  *)
    echo "error: DbWriteMode must be one of auto|always|never" >&2
    exit 2
    ;;
esac
if [[ "${max_log_mb}" -lt 1 ]]; then
  echo "error: MaxLogMB must be >= 1" >&2
  exit 2
fi
if [[ "${max_log_backups}" -lt 0 ]]; then
  echo "error: MaxLogBackups must be >= 0" >&2
  exit 2
fi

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

sync_script="${PROJECT_ROOT}/scripts/build_library_dependency_mirror.py"
if [[ ! -f "${sync_script}" ]]; then
  echo "error: Missing script: ${sync_script}" >&2
  exit 1
fi

args=(
  "scripts/build_library_dependency_mirror.py"
  "--repo-root" "${PROJECT_ROOT}"
  "--db-write-mode" "${db_write_mode}"
)
[[ ${dry_run} -eq 1 ]] && args+=("--dry-run")

log_dir="${PROJECT_ROOT}/artifacts/automation"
mkdir -p "${log_dir}"
log_path="${log_dir}/library_dependency_mirror_scheduler.log"
run_stamp="$(date +'%Y%m%d_%H%M%S')"
run_log_path="${log_dir}/library_dependency_mirror_scheduler_${run_stamp}_$$.log"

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
display="${python_host} ${args[*]}"
write_index_line "dep-mirror-scheduler start"
write_index_line "command: ${display}"
write_index_line "run_log: ${run_log_path}"

set +e
(
  cd "${PROJECT_ROOT}"
  "${python_host}" "${args[@]}"
) >"${run_log_path}" 2>&1
exit_code=$?
set -e

write_index_line "dep-mirror-scheduler done exit=${exit_code}"
exit "${exit_code}"
