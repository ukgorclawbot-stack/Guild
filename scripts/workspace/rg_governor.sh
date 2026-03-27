#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

watch_seconds=0
poll_ms=250
priority="BelowNormal"
max_cores=2
log_path=""
dry_run=0

usage() {
  cat <<'EOF'
Usage: bash scripts/workspace/rg_governor.sh [options]

Options:
  -WatchSeconds <n>            Watch window in seconds (default: 0 = continuous)
  -PollMs <n>                  Poll interval in milliseconds (default: 250)
  -Priority <Idle|BelowNormal|Normal>   Nice level mapping
  -MaxCores <n>                Bind rg processes to first N cores (default: 2)
  -LogPath <path>              Optional CSV output path
  -DryRun                      Observe and log only; no renice/taskset changes
  -h | --help                  Show help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -WatchSeconds|--watch-seconds)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      watch_seconds="$2"
      shift 2
      ;;
    -PollMs|--poll-ms)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      poll_ms="$2"
      shift 2
      ;;
    -Priority|--priority)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      priority="$2"
      shift 2
      ;;
    -MaxCores|--max-cores)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      max_cores="$2"
      shift 2
      ;;
    -LogPath|--log-path)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      log_path="$2"
      shift 2
      ;;
    -DryRun|--dry-run)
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
      exit 2
      ;;
  esac
done

if [[ "${poll_ms}" -lt 100 ]]; then
  echo "error: PollMs must be at least 100" >&2
  exit 2
fi
if [[ "${max_cores}" -lt 0 ]]; then
  echo "error: MaxCores cannot be negative" >&2
  exit 2
fi

case "${priority}" in
  Idle) nice_value=19 ;;
  BelowNormal) nice_value=10 ;;
  Normal) nice_value=0 ;;
  *)
    echo "error: Priority must be one of Idle, BelowNormal, Normal" >&2
    exit 2
    ;;
esac

logical_cores="$(nproc 2>/dev/null || echo 1)"
effective_cores="${max_cores}"
if [[ "${effective_cores}" -gt "${logical_cores}" ]]; then
  effective_cores="${logical_cores}"
fi
if [[ "${effective_cores}" -le 0 ]]; then
  affinity_desc="full"
  affinity_spec=""
else
  affinity_desc="0-$((effective_cores - 1))"
  affinity_spec="${affinity_desc}"
fi

if [[ -z "${log_path}" ]]; then
  stamp="$(date +'%Y%m%d_%H%M%S')"
  log_path="${REPO_ROOT}/artifacts/diagnostics/rg_governor_${stamp}.csv"
fi

echo "rg governor: priority=${priority} maxCores=${effective_cores}/${logical_cores} poll=${poll_ms}ms"
if [[ "${watch_seconds}" -gt 0 ]]; then
  echo "watch window: ${watch_seconds} seconds"
else
  echo "watch window: continuous (Ctrl+C to stop)"
fi
if [[ "${dry_run}" -eq 1 ]]; then
  echo "dry-run: no process changes will be applied"
fi

sample_rows() {
  ps -eo pid=,ppid=,comm=,args= | awk '
    {
      cmd=$3
      if (cmd=="rg" || cmd=="rg.exe") {
        pid=$1
        ppid=$2
        $1=""; $2=""; $3=""
        sub(/^ +/, "", $0)
        print pid "\t" ppid "\t" cmd "\t" $0
      }
    }
  '
}

tmp_rows="$(mktemp)"
trap 'rm -f "${tmp_rows}"' EXIT
declare -A seen=()

if [[ "${watch_seconds}" -gt 0 ]]; then
  end_epoch=$(( $(date +%s) + watch_seconds ))
else
  end_epoch=0
fi

while true; do
  if [[ "${end_epoch}" -gt 0 && "$(date +%s)" -ge "${end_epoch}" ]]; then
    break
  fi

  while IFS=$'\t' read -r pid ppid name cmdline; do
    [[ -n "${pid}" ]] || continue
    if [[ -n "${seen[${pid}]:-}" ]]; then
      continue
    fi
    seen["${pid}"]=1

    parent_name="$(ps -p "${ppid}" -o comm= 2>/dev/null | xargs || true)"
    grand_pid="$(ps -p "${ppid}" -o ppid= 2>/dev/null | xargs || true)"
    grand_name=""
    if [[ -n "${grand_pid}" ]]; then
      grand_name="$(ps -p "${grand_pid}" -o comm= 2>/dev/null | xargs || true)"
    fi

    priority_applied="(unchanged)"
    affinity_applied="(unchanged)"
    apply_error=""

    if [[ "${dry_run}" -eq 1 ]]; then
      priority_applied="${priority}"
      affinity_applied="${affinity_desc}"
    else
      if command -v renice >/dev/null 2>&1; then
        if renice -n "${nice_value}" -p "${pid}" >/dev/null 2>&1; then
          priority_applied="${priority}"
        else
          apply_error="renice_failed"
        fi
      else
        apply_error="renice_unavailable"
      fi

      if [[ -n "${affinity_spec}" ]]; then
        if command -v taskset >/dev/null 2>&1; then
          if taskset -pc "${affinity_spec}" "${pid}" >/dev/null 2>&1; then
            affinity_applied="${affinity_spec}"
          else
            [[ -n "${apply_error}" ]] && apply_error="${apply_error};"
            apply_error="${apply_error}taskset_failed"
          fi
        else
          [[ -n "${apply_error}" ]] && apply_error="${apply_error};"
          apply_error="${apply_error}taskset_unavailable"
        fi
      else
        affinity_applied="full"
      fi
    fi

    now="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
      "${now}" "${pid}" "${ppid}" "${parent_name}" "${grand_pid}" "${grand_name}" \
      "${priority_applied}" "${affinity_applied}" "${apply_error}" "${cmdline}" >>"${tmp_rows}"

    if [[ -n "${apply_error}" ]]; then
      echo "[warn] rg pid ${pid}: ${apply_error}"
    else
      echo "[governed] rg pid ${pid} parent=${parent_name} priority=${priority_applied} affinity=${affinity_applied}"
    fi
  done < <(sample_rows || true)

  sleep "$(awk "BEGIN {print ${poll_ms}/1000}")"
done

if [[ ! -s "${tmp_rows}" ]]; then
  echo "No rg processes observed."
  exit 0
fi

mkdir -p "$(dirname "${log_path}")"
{
  echo "SeenAt,PID,ParentPID,Parent,GrandParentPID,GrandParent,Priority,Affinity,Error,CommandLine"
  awk -F'\t' '{ gsub(/"/, "\"\"", $10); printf "\"%s\",%s,%s,\"%s\",%s,\"%s\",\"%s\",\"%s\",\"%s\",\"%s\"\n", $1, $2, $3, $4, $5, $6, $7, $8, $9, $10 }' "${tmp_rows}"
} >"${log_path}"

count="$(wc -l <"${tmp_rows}" | xargs)"
echo "Governed ${count} rg process(es)."
echo "Wrote log: ${log_path}"
