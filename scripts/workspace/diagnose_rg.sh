#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

top=30
watch_seconds=0
poll_ms=250
log_path=""

usage() {
  cat <<'EOF'
Usage: bash scripts/workspace/diagnose_rg.sh [options]

Options:
  -Top <n>           Maximum entries to print (default: 30)
  -WatchSeconds <n>  Watch window in seconds (default: 0 = one-shot snapshot)
  -PollMs <n>        Poll interval in milliseconds for watch mode (default: 250)
  -LogPath <path>    Optional CSV output path (watch mode)
  -h | --help        Show help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -Top|--top)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      top="$2"
      shift 2
      ;;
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
    -LogPath|--log-path)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      log_path="$2"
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

if [[ "${poll_ms}" -lt 100 ]]; then
  echo "error: PollMs must be at least 100" >&2
  exit 2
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

if [[ "${watch_seconds}" -le 0 ]]; then
  echo "Active rg processes (if any):"
  rows="$(sample_rows || true)"
  if [[ -z "${rows}" ]]; then
    echo "(none)"
    exit 0
  fi
  printf '%s\n' "${rows}" | head -n "${top}" | awk -F'\t' '
    BEGIN { printf "%-8s %-8s %-12s %s\n", "PID", "PPID", "NAME", "COMMAND" }
    { printf "%-8s %-8s %-12s %s\n", $1, $2, $3, $4 }
  '
  exit 0
fi

echo "Watching rg spawns for ${watch_seconds} seconds (poll ${poll_ms}ms)..."
end_epoch=$(( $(date +%s) + watch_seconds ))
tmp_samples="$(mktemp)"
trap 'rm -f "${tmp_samples}"' EXIT

while [[ "$(date +%s)" -lt "${end_epoch}" ]]; do
  now="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
  while IFS=$'\t' read -r pid ppid name cmdline; do
    [[ -n "${pid}" ]] || continue
    p_name="$(ps -p "${ppid}" -o comm= 2>/dev/null | xargs || true)"
    gp_pid="$(ps -p "${ppid}" -o ppid= 2>/dev/null | xargs || true)"
    gp_name=""
    if [[ -n "${gp_pid}" ]]; then
      gp_name="$(ps -p "${gp_pid}" -o comm= 2>/dev/null | xargs || true)"
    fi
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "${now}" "${pid}" "${ppid}" "${p_name}" "${gp_pid}" "${gp_name}" "${cmdline}" >>"${tmp_samples}"
  done < <(sample_rows || true)
  sleep "$(awk "BEGIN {print ${poll_ms}/1000}")"
done

if [[ ! -s "${tmp_samples}" ]]; then
  echo "No rg processes seen during watch window."
  exit 0
fi

unique_count="$(sort -u "${tmp_samples}" | wc -l | xargs)"
sample_count="$(wc -l <"${tmp_samples}" | xargs)"
echo "Seen ${sample_count} samples across ${unique_count} unique process signatures."
echo "Top matches:"
sort -u "${tmp_samples}" | head -n "${top}" | awk -F'\t' '
  BEGIN { printf "%-22s %-8s %-8s %-14s %-8s %-14s %s\n", "SeenAt", "PID", "PPID", "Parent", "GPPID", "GrandParent", "Command" }
  { printf "%-22s %-8s %-8s %-14s %-8s %-14s %s\n", $1, $2, $3, $4, $5, $6, $7 }
'

if [[ -z "${log_path}" ]]; then
  stamp="$(date +'%Y%m%d_%H%M%S')"
  log_path="${REPO_ROOT}/artifacts/diagnostics/rg_watch_${stamp}.csv"
fi
mkdir -p "$(dirname "${log_path}")"
{
  echo "SeenAt,PID,ParentPID,Parent,GrandParentPID,GrandParent,CommandLine"
  awk -F'\t' '{ gsub(/"/, "\"\"", $7); printf "\"%s\",%s,%s,\"%s\",%s,\"%s\",\"%s\"\n", $1, $2, $3, $4, $5, $6, $7 }' "${tmp_samples}"
} >"${log_path}"
echo "Wrote detailed samples to: ${log_path}"
