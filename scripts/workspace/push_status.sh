#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_LIB_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
LIB_ROOT="${1:-${DEFAULT_LIB_ROOT}}"

repos=(
  "AaroneousAutomationSuite"
  "alexa-skills-kit-sdk-for-java"
  "chatterbox"
)

echo "push-status"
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
  echo "branch: ${branch}"

  upstream=""
  if upstream="$(git -C "${repo_path}" rev-parse --abbrev-ref --symbolic-full-name "@{upstream}" 2>/dev/null)"; then
    echo "upstream: ${upstream}"
    counts="$(git -C "${repo_path}" rev-list --left-right --count "${upstream}...HEAD" 2>/dev/null || echo "0 0")"
    behind="$(echo "${counts}" | awk '{print $1}')"
    ahead="$(echo "${counts}" | awk '{print $2}')"
    echo "ahead: ${ahead}"
    echo "behind: ${behind}"
    if [[ "${ahead}" -gt 0 ]]; then
      echo "pending_local_commits:"
      git -C "${repo_path}" log --oneline "${upstream}..HEAD" | sed -n '1,12p'
    else
      echo "pending_local_commits: none"
    fi
  else
    echo "upstream: <none>"
    echo "pending_local_commits: unknown (no tracking branch)"
  fi
  echo
done
