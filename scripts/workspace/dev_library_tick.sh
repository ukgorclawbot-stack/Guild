#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_LIB_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
LIB_ROOT="${DEFAULT_LIB_ROOT}"
RUN_VALIDATE=0

for arg in "$@"; do
  case "$arg" in
    --validate)
      RUN_VALIDATE=1
      ;;
    *)
      LIB_ROOT="$arg"
      ;;
  esac
done

repos=(
  "AaroneousAutomationSuite"
  "alexa-skills-kit-sdk-for-java"
  "chatterbox"
)

echo "dev-library tick"
echo "root: ${LIB_ROOT}"
echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo

for repo in "${repos[@]}"; do
  repo_path="${LIB_ROOT}/${repo}"
  echo "== ${repo} =="
  if [[ ! -d "${repo_path}/.git" ]]; then
    echo "missing git repo: ${repo_path}"
    echo
    continue
  fi

  branch="$(git -C "${repo_path}" rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)"
  head="$(git -C "${repo_path}" log -1 --pretty=format:'%h %ad %s' --date=short 2>/dev/null || echo unknown)"

  echo "branch: ${branch}"
  echo "head:   ${head}"

  if [[ "${repo}" == "AaroneousAutomationSuite" ]]; then
    # Path-scoped to avoid expensive full-repo status on very large worktrees.
    status_count="$(timeout 8 sh -c "git -C \"${repo_path}\" status --short -uno -- docs/planning core/comm scripts/workspace tests 2>/dev/null | wc -l" || echo timeout)"
    echo "scoped_status_count(docs/planning core/comm scripts/workspace tests): ${status_count}"
  else
    status_count="$(git -C "${repo_path}" status --short -uno | wc -l | tr -d ' ')"
    echo "status_count: ${status_count}"
  fi

  if [[ "${RUN_VALIDATE}" -eq 1 && "${repo}" == "AaroneousAutomationSuite" ]]; then
    echo "validation: boundary + strict comm tests"
    (
      cd "${repo_path}"
      python3 scripts/check_architecture_boundaries.py --fail-on-new >/dev/null
      python3 -m pytest -q \
        tests/test_envelope_contracts_validate.py \
        tests/test_comm_inbound_validation.py \
        tests/test_comm_outbound_validation.py \
        tests/test_comm_strict_smoke_edges.py >/dev/null
    ) && echo "validation_result: pass" || echo "validation_result: fail"
  fi

  echo
done

echo "next:"
echo "1. pick next batch from docs/planning/DEV_LIBRARY_EXECUTION_BATCHES.md"
echo "2. run path-scoped validation only for touched surfaces"
echo "3. commit and push per batch"
