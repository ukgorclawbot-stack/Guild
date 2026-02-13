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

  upstream="$(git -C "${repo_path}" rev-parse --abbrev-ref --symbolic-full-name "@{upstream}" 2>/dev/null || true)"
  if [[ -n "${upstream}" ]]; then
    echo "upstream: ${upstream}"
    upstream_remote="${upstream%%/*}"
  else
    echo "upstream: <none>"
    upstream_remote=""
  fi

  branch_push_remote="$(git -C "${repo_path}" config --get "branch.${branch}.pushRemote" || true)"
  repo_push_default="$(git -C "${repo_path}" config --get remote.pushDefault || true)"

  push_route="origin-default"
  if [[ -n "${branch_push_remote}" ]]; then
    push_remote="${branch_push_remote}"
    push_route="branch.pushRemote"
  elif [[ -n "${repo_push_default}" ]]; then
    push_remote="${repo_push_default}"
    push_route="remote.pushDefault"
  elif [[ -n "${upstream_remote}" ]]; then
    push_remote="${upstream_remote}"
    push_route="upstream"
  else
    push_remote="origin"
  fi
  echo "push_remote: ${push_remote} (${push_route})"

  compare_ref=""
  compare_note=""
  if git -C "${repo_path}" show-ref --verify --quiet "refs/remotes/${push_remote}/${branch}"; then
    compare_ref="${push_remote}/${branch}"
    compare_note="comparison_base: ${compare_ref} (push remote)"
  elif [[ -n "${upstream}" ]]; then
    compare_ref="${upstream}"
  else
    if git -C "${repo_path}" show-ref --verify --quiet "refs/remotes/origin/${branch}"; then
      compare_ref="origin/${branch}"
      compare_note="comparison_base: ${compare_ref} (branch-name fallback)"
    else
      default_remote_head="$(git -C "${repo_path}" symbolic-ref -q --short refs/remotes/origin/HEAD || true)"
      if [[ -n "${default_remote_head}" ]]; then
        compare_ref="${default_remote_head}"
        compare_note="comparison_base: ${compare_ref} (origin/HEAD fallback)"
      fi
    fi
  fi

  if [[ -n "${compare_ref}" ]]; then
    if [[ -n "${compare_note}" ]]; then
      echo "${compare_note}"
    fi
    counts="$(git -C "${repo_path}" rev-list --left-right --count "${compare_ref}...HEAD" 2>/dev/null || echo "0 0")"
    behind="$(echo "${counts}" | awk '{print $1}')"
    ahead="$(echo "${counts}" | awk '{print $2}')"
    echo "ahead: ${ahead}"
    echo "behind: ${behind}"
    if [[ "${ahead}" -gt 0 ]]; then
      echo "pending_local_commits:"
      git -C "${repo_path}" log --oneline "${compare_ref}..HEAD" | sed -n '1,12p'
    else
      echo "pending_local_commits: none"
    fi
  else
    echo "pending_local_commits: unknown (no tracking or fallback base)"
  fi
  echo
done
