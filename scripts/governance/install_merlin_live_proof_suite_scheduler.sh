#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
BRIDGE_SCRIPT="${SCRIPT_DIR}/../workspace/_powershell_bridge.sh"
PS_SCRIPT="${SCRIPT_DIR}/install_merlin_live_proof_suite_scheduler.ps1"

TASK_NAME="AAS_Merlin_LiveProofSuite_30m"
EVERY_MINUTES="30"
AT_LOGON=0
DRY_RUN=0
STATUS=0
REMOVE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    -TaskName|--task-name)
      TASK_NAME="${2:-$TASK_NAME}"
      shift 2
      ;;
    -EveryMinutes|--every-minutes)
      EVERY_MINUTES="${2:-$EVERY_MINUTES}"
      shift 2
      ;;
    -AtLogon|--at-logon)
      AT_LOGON=1
      shift
      ;;
    -DryRun|--dry-run)
      DRY_RUN=1
      shift
      ;;
    -Status|--status)
      STATUS=1
      shift
      ;;
    -Remove|--remove)
      REMOVE=1
      shift
      ;;
    *)
      shift
      ;;
  esac
done

if [[ -f "${BRIDGE_SCRIPT}" ]]; then
  # shellcheck disable=SC1090
  source "${BRIDGE_SCRIPT}"
  ARGS=("-TaskName" "${TASK_NAME}" "-EveryMinutes" "${EVERY_MINUTES}")
  [[ "${AT_LOGON}" -eq 1 ]] && ARGS+=("-AtLogon")
  [[ "${DRY_RUN}" -eq 1 ]] && ARGS+=("-DryRun")
  [[ "${STATUS}" -eq 1 ]] && ARGS+=("-Status")
  [[ "${REMOVE}" -eq 1 ]] && ARGS+=("-Remove")
  aas_exec_powershell_file "${PS_SCRIPT}" "${ARGS[@]}"
  exit $?
fi

if [[ "${DRY_RUN}" -eq 1 ]]; then
  echo "Dry-run: merlin live-proof scheduler install plan"
  echo "  ProjectRoot: ${PROJECT_ROOT}"
  echo "  TaskName: ${TASK_NAME}"
  echo "  EveryMinutes: ${EVERY_MINUTES}"
  echo "  AtLogon: $([[ "${AT_LOGON}" -eq 1 ]] && echo true || echo false)"
  echo "  Status: $([[ "${STATUS}" -eq 1 ]] && echo true || echo false)"
  echo "  Remove: $([[ "${REMOVE}" -eq 1 ]] && echo true || echo false)"
  exit 0
fi

echo "PowerShell bridge is unavailable and no dry-run requested; scheduler install requires PowerShell." >&2
exit 127
