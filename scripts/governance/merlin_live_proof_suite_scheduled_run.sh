#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
BRIDGE_SCRIPT="${SCRIPT_DIR}/../workspace/_powershell_bridge.sh"
PS_SCRIPT="${SCRIPT_DIR}/merlin_live_proof_suite_scheduled_run.ps1"

RUNTIME_BASE_URL="http://127.0.0.1:8001"
HUB_BASE_URL="http://127.0.0.1:8000"
API_KEY="merlin-secret-key"
DRY_RUN=0
PASSTHROUGH_ARGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    -RuntimeBaseUrl|--runtime-base-url)
      RUNTIME_BASE_URL="${2:-$RUNTIME_BASE_URL}"
      shift 2
      ;;
    -HubBaseUrl|--hub-base-url)
      HUB_BASE_URL="${2:-$HUB_BASE_URL}"
      shift 2
      ;;
    -ApiKey|--api-key)
      API_KEY="${2:-$API_KEY}"
      shift 2
      ;;
    -DryRun|--dry-run)
      DRY_RUN=1
      shift
      ;;
    *)
      PASSTHROUGH_ARGS+=("$1")
      shift
      ;;
  esac
done

if [[ -f "${BRIDGE_SCRIPT}" ]]; then
  # Preferred path on environments with bridge + PowerShell support.
  # shellcheck disable=SC1090
  source "${BRIDGE_SCRIPT}"
  REINJECT_ARGS=()
  [[ "${DRY_RUN}" -eq 1 ]] && REINJECT_ARGS+=("-DryRun")
  REINJECT_ARGS+=("-RuntimeBaseUrl" "${RUNTIME_BASE_URL}" "-HubBaseUrl" "${HUB_BASE_URL}" "-ApiKey" "${API_KEY}")
  REINJECT_ARGS+=("${PASSTHROUGH_ARGS[@]}")
  aas_exec_powershell_file "${PS_SCRIPT}" "${REINJECT_ARGS[@]}"
  exit $?
fi

if [[ "${DRY_RUN}" -eq 1 ]]; then
  echo "Dry-run: merlin live-proof suite scheduler run plan"
  echo "  ProjectRoot: ${PROJECT_ROOT}"
  echo "  RuntimeBaseUrl: ${RUNTIME_BASE_URL}"
  echo "  HubBaseUrl: ${HUB_BASE_URL}"
  echo "  Command: python3 scripts/governance/run_merlin_live_proof_suite.py --repo-root ${PROJECT_ROOT} --runtime-base-url ${RUNTIME_BASE_URL} --hub-base-url ${HUB_BASE_URL} --api-key ${API_KEY}"
  exit 0
fi

PYTHON_BIN="$(command -v python3 || command -v python || true)"
if [[ -z "${PYTHON_BIN}" ]]; then
  echo "No Python executable found for fallback scheduler run." >&2
  exit 127
fi

LOG_DIR="${PROJECT_ROOT}/artifacts/automation"
LOG_PATH="${LOG_DIR}/merlin_live_proof_suite_scheduler.log"
mkdir -p "${LOG_DIR}"
START_TS="$(date +"%Y-%m-%dT%H:%M:%S")"
CMD_STR="${PYTHON_BIN} ${SCRIPT_DIR}/run_merlin_live_proof_suite.py --repo-root ${PROJECT_ROOT} --runtime-base-url ${RUNTIME_BASE_URL} --hub-base-url ${HUB_BASE_URL} --api-key ${API_KEY}"
echo "[${START_TS}] merlin-live-proof-suite start" >> "${LOG_PATH}"
echo "[${START_TS}] command: ${CMD_STR}" >> "${LOG_PATH}"

set +e
"${PYTHON_BIN}" "${SCRIPT_DIR}/run_merlin_live_proof_suite.py" \
  --repo-root "${PROJECT_ROOT}" \
  --runtime-base-url "${RUNTIME_BASE_URL}" \
  --hub-base-url "${HUB_BASE_URL}" \
  --api-key "${API_KEY}" \
  "${PASSTHROUGH_ARGS[@]}"
RC=$?
set -e

DONE_TS="$(date +"%Y-%m-%dT%H:%M:%S")"
echo "[${DONE_TS}] merlin-live-proof-suite done exit=${RC}" >> "${LOG_PATH}"
exit "${RC}"
