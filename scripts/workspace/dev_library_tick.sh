#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_LIB_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
LIB_ROOT="${DEFAULT_LIB_ROOT}"
RUN_VALIDATE=0
RUN_LINE_ENDINGS=0
RUN_DOCS_LINKS=0
RUN_PUSH_STATUS=0

for arg in "$@"; do
  case "$arg" in
    --validate)
      RUN_VALIDATE=1
      ;;
    --line-endings)
      RUN_LINE_ENDINGS=1
      ;;
    --docs-links)
      RUN_DOCS_LINKS=1
      ;;
    --push-status)
      RUN_PUSH_STATUS=1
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
NEXT_BATCH=""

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
  ready_score=100
  repo_recommendation=""

  if [[ "${repo}" == "AaroneousAutomationSuite" ]]; then
    # Path-scoped to avoid expensive full-repo status on very large worktrees.
    status_count="$(timeout 8 sh -c "git -C \"${repo_path}\" status --short -uno -- docs/planning core/comm scripts/workspace tests 2>/dev/null | wc -l" || echo timeout)"
    echo "scoped_status_count(docs/planning core/comm scripts/workspace tests): ${status_count}"
    if [[ "${status_count}" == "timeout" ]]; then
      ready_score=0
      repo_recommendation="Batch 0 (status timeout triage)"
    else
      if [[ "${status_count}" -gt 90 ]]; then
        ready_score=5
      else
        ready_score=$((100 - status_count))
      fi
      if [[ "${status_count}" -gt 30 ]]; then
        repo_recommendation="Batch 0 (worktree stabilization)"
      fi
    fi

    if [[ "${RUN_LINE_ENDINGS}" -eq 1 ]]; then
      echo "line_endings: auditing tracked files in scoped paths"
      line_output="$(
        "${repo_path}/scripts/workspace/line_ending_audit.sh" "${repo_path}" \
          docs/planning core/comm scripts/workspace tests
      )"
      echo "${line_output}"
      line_issues="$(printf '%s\n' "${line_output}" | sed -n 's/^crlf_or_mixed: \([0-9][0-9]*\).*/\1/p' | tr -d ' \r')"
      if [[ -n "${line_issues}" && "${line_issues}" -gt 0 ]]; then
        sample_total="$(printf '%s\n' "${line_output}" | awk '/^- /{n++} END{print n+0}' | tr -d ' \r')"
        non_windows_samples="$(printf '%s\n' "${line_output}" | awk '/^- /{p=$2; if (p !~ /\.(ps1|bat|cmd|sln|csproj|props|targets)$/) n++} END{print n+0}' | tr -d ' \r')"
        if [[ "${line_issues}" -le 20 && "${sample_total}" -gt 0 && "${non_windows_samples}" -eq 0 ]]; then
          :
        else
          repo_recommendation="Batch 0 (worktree line-ending stabilization)"
          ready_score=$((ready_score > 85 ? 85 : ready_score))
        fi
      fi
    fi
    if [[ "${RUN_DOCS_LINKS}" -eq 1 ]]; then
      echo "docs_links: checking roadmap/index pathing"
      docs_output="$(
        python3 "${repo_path}/scripts/workspace/check_markdown_links.py" \
          --repo-root "${repo_path}" \
          --roots docs/ROADMAP.md docs/README.md docs/planning/README.md
      )"
      echo "${docs_output}"
      missing_links="$(printf '%s\n' "${docs_output}" | awk -F: '/^missing_links:/{gsub(/ /, "", $2); print $2}')"
      if [[ -n "${missing_links}" && "${missing_links}" -gt 0 ]]; then
        repo_recommendation="Batch 1 (AAS roadmap/pathing consistency)"
        ready_score=$((ready_score > 70 ? 70 : ready_score))
      fi
    fi
  else
    status_count="$(git -C "${repo_path}" status --short -uno | wc -l | tr -d ' ')"
    echo "status_count: ${status_count}"
    penalty=$((status_count * 4))
    if [[ "${penalty}" -gt 95 ]]; then
      ready_score=5
    else
      ready_score=$((100 - penalty))
    fi
  fi

  if [[ "${repo}" == "chatterbox" ]]; then
    if git -C "${repo_path}" status --short -- README.md | grep -q "^ D README\\.md"; then
      echo "blocker: README.md deleted while pyproject references README.md"
      repo_recommendation="Batch 4 (packaging standardization)"
      ready_score=$((ready_score > 20 ? 20 : ready_score))
    fi
  elif [[ "${repo}" == "alexa-skills-kit-sdk-for-java" ]]; then
    deleted_count="$(git -C "${repo_path}" status --short -uno | awk '/^ D /{n++} END{print n+0}')"
    echo "deleted_paths: ${deleted_count}"
    if [[ "${deleted_count}" -gt 0 ]]; then
      repo_recommendation="Batch 6 (java migration completion + file restoration)"
      ready_score=$((ready_score > 25 ? 25 : ready_score))
    fi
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

  echo "ready_score: ${ready_score}/100"
  if [[ -n "${repo_recommendation}" ]]; then
    echo "recommended_batch: ${repo_recommendation}"
    if [[ -z "${NEXT_BATCH}" ]]; then
      NEXT_BATCH="${repo_recommendation}"
    fi
  else
    echo "recommended_batch: none"
  fi

  echo
done

if [[ -z "${NEXT_BATCH}" ]]; then
  NEXT_BATCH="None (all current gates green; push pending)"
fi

if [[ "${RUN_PUSH_STATUS}" -eq 1 ]]; then
  echo
  "${SCRIPT_DIR}/push_status.sh" "${LIB_ROOT}"
fi

echo "suggested_next_batch: ${NEXT_BATCH}"
echo "next:"
echo "1. pick next batch from docs/planning/DEV_LIBRARY_EXECUTION_BATCHES.md"
echo "2. run path-scoped validation only for touched surfaces"
echo "3. commit and push per batch"
