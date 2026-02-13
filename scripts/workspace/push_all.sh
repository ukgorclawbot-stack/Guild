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
    dry_cmd=(git -C "${repo_path}" push --dry-run)
    real_cmd=(git -C "${repo_path}" push)
    push_ok_label="push: ok"
    push_fail_label="push: failed"
  else
    dry_cmd=(git -C "${repo_path}" push --dry-run -u origin "${branch}")
    real_cmd=(git -C "${repo_path}" push -u origin "${branch}")
    push_ok_label="push: ok (upstream set)"
    push_fail_label="push: failed (could not set upstream)"
  fi

  set +e
  dry_output="$("${dry_cmd[@]}" 2>&1)"
  dry_rc=$?
  set -e

  if [[ "${dry_rc}" -ne 0 ]]; then
    if printf '%s\n' "${dry_output}" | rg -qi "could not read Username|Authentication failed|terminal prompts disabled|Permission denied"; then
      echo "push_preflight: auth_unavailable"
    else
      echo "push_preflight: failed"
    fi
    printf '%s\n' "${dry_output}" | sed -n '1,3p'
    echo "${push_fail_label}"
    echo
    continue
  fi

  set +e
  real_output="$("${real_cmd[@]}" 2>&1)"
  real_rc=$?
  set -e
  if [[ "${real_rc}" -eq 0 ]]; then
    echo "${push_ok_label}"
    if [[ -n "${real_output}" ]]; then
      printf '%s\n' "${real_output}" | sed -n '1,3p'
    fi
  else
    echo "${push_fail_label}"
    printf '%s\n' "${real_output}" | sed -n '1,3p'
  fi
  echo
done
