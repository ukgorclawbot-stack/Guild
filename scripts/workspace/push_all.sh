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

echo "push-all"
echo "root: ${LIB_ROOT}"
echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo

for repo in "${repos[@]}"; do
  repo_path="${LIB_ROOT}/${repo}"
  echo "== ${repo} =="
  if [[ ! -d "${repo_path}/.git" ]]; then
    echo "skip: missing git repo"
    echo
    continue
  fi

  branch="$(git -C "${repo_path}" rev-parse --abbrev-ref HEAD)"
  echo "branch: ${branch}"

  if git -C "${repo_path}" rev-parse --abbrev-ref --symbolic-full-name "@{upstream}" >/dev/null 2>&1; then
    if git -C "${repo_path}" push; then
      echo "push: ok"
    else
      echo "push: failed"
    fi
  else
    if git -C "${repo_path}" push -u origin "${branch}"; then
      echo "push: ok (upstream set)"
    else
      echo "push: failed (could not set upstream)"
    fi
  fi
  echo
done
