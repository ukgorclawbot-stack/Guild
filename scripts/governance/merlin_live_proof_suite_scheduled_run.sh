#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../workspace/_powershell_bridge.sh"

PS_SCRIPT="${SCRIPT_DIR}/merlin_live_proof_suite_scheduled_run.ps1"
aas_exec_powershell_file "${PS_SCRIPT}" "$@"
