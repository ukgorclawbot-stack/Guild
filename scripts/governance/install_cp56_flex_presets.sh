#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PS_SCRIPT="${SCRIPT_DIR}/install_cp56_flex_presets.ps1"

is_dry_run=0
for arg in "$@"; do
  case "$arg" in
    -DryRun|--dry-run) is_dry_run=1 ;;
  esac
done

run_ps() {
  if command -v powershell.exe >/dev/null 2>&1; then
    local ps_file="${PS_SCRIPT}"
    if command -v wslpath >/dev/null 2>&1; then
      ps_file="$(wslpath -w "${PS_SCRIPT}")"
    fi
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "${ps_file}" "$@"
    return 0
  fi
  if command -v pwsh >/dev/null 2>&1; then
    pwsh -NoProfile -ExecutionPolicy Bypass -File "${PS_SCRIPT}" "$@"
    return 0
  fi
  if command -v powershell >/dev/null 2>&1; then
    powershell -NoProfile -ExecutionPolicy Bypass -File "${PS_SCRIPT}" "$@"
    return 0
  fi
  return 1
}

if run_ps "$@"; then
  exit 0
fi

if [[ ${is_dry_run} -eq 1 ]]; then
  echo "Dry-run: scheduler preset install plan"
  echo "  - AAS_CP56_SteadyMatrix_15m"
  echo "  - AAS_CP56_ObserveLoop_5m"
  echo "  - AAS_CP56_DispatchOnly_20m"
  exit 0
fi

echo "error: Windows PowerShell executable not found (expected powershell.exe)." >&2
exit 1
