#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
LIB_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
ATTEMPT_PUSH=0

for arg in "$@"; do
  case "$arg" in
    --attempt-push)
      ATTEMPT_PUSH=1
      ;;
    *)
      LIB_ROOT="$arg"
      ;;
  esac
done

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_DIR="${REPO_ROOT}/artifacts/workspace"
OUT_FILE="${OUT_DIR}/dev_library_tick_${STAMP}.log"
mkdir -p "${OUT_DIR}"

echo "run-batch-cycle"
echo "repo_root: ${REPO_ROOT}"
echo "lib_root: ${LIB_ROOT}"
echo "report: ${OUT_FILE}"
echo

"${REPO_ROOT}/scripts/workspace/auth_preflight.sh" "${LIB_ROOT}" || true
echo

"${REPO_ROOT}/scripts/workspace/dev_library_tick.sh" \
  "${LIB_ROOT}" \
  --validate \
  --line-endings \
  --docs-links \
  --push-status | tee "${OUT_FILE}"

next_batch="$(awk -F': ' '/^suggested_next_batch:/{print $2}' "${OUT_FILE}" | tail -n 1)"

echo
echo "cycle-summary"
if [[ -n "${next_batch}" ]]; then
  echo "suggested_next_batch: ${next_batch}"
else
  echo "suggested_next_batch: unavailable"
fi
echo "report_saved: ${OUT_FILE}"

if [[ "${ATTEMPT_PUSH}" -eq 1 ]]; then
  echo
  echo "push-attempt"
  "${REPO_ROOT}/scripts/workspace/push_all.sh" "${LIB_ROOT}"
fi
