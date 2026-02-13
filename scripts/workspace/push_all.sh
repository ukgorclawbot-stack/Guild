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

DOTENV_TOKEN_KEY=""
DOTENV_TOKEN_VALUE=""
DOTENV_TOKEN_FILE=""
AUTH_TOKEN_VALUE=""
AUTH_TOKEN_SOURCE="none"

read_dotenv_token() {
  local file="$1"
  [[ -f "${file}" ]] || return 1
  while IFS= read -r line || [[ -n "${line}" ]]; do
    line="${line#"${line%%[![:space:]]*}"}"
    [[ -z "${line}" || "${line:0:1}" == "#" ]] && continue
    line="${line#export }"
    [[ "${line}" == *"="* ]] || continue
    local key="${line%%=*}"
    local val="${line#*=}"
    key="${key//[[:space:]]/}"
    val="${val#"${val%%[![:space:]]*}"}"
    val="${val%"${val##*[![:space:]]}"}"
    [[ -n "${val}" ]] || continue

    if [[ "${val:0:1}" == '"' && "${val: -1}" == '"' && "${#val}" -ge 2 ]]; then
      val="${val:1:-1}"
    elif [[ "${val:0:1}" == "'" && "${val: -1}" == "'" && "${#val}" -ge 2 ]]; then
      val="${val:1:-1}"
    fi

    case "${key}" in
      GITHUB_TOKEN|GH_TOKEN|GIT_TOKEN)
        [[ -n "${val}" ]] || continue
        DOTENV_TOKEN_KEY="${key}"
        DOTENV_TOKEN_VALUE="${val}"
        DOTENV_TOKEN_FILE="${file}"
        return 0
        ;;
    esac
  done < "${file}"
  return 1
}

resolve_auth_token() {
  if [[ -n "${GITHUB_TOKEN:-}" ]]; then
    AUTH_TOKEN_VALUE="${GITHUB_TOKEN}"
    AUTH_TOKEN_SOURCE="env:GITHUB_TOKEN"
  elif [[ -n "${GH_TOKEN:-}" ]]; then
    AUTH_TOKEN_VALUE="${GH_TOKEN}"
    AUTH_TOKEN_SOURCE="env:GH_TOKEN"
  elif [[ -n "${GIT_TOKEN:-}" ]]; then
    AUTH_TOKEN_VALUE="${GIT_TOKEN}"
    AUTH_TOKEN_SOURCE="env:GIT_TOKEN"
  elif read_dotenv_token "${LIB_ROOT}/.env"; then
    AUTH_TOKEN_VALUE="${DOTENV_TOKEN_VALUE}"
    AUTH_TOKEN_SOURCE="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
  elif read_dotenv_token "${LIB_ROOT}/AaroneousAutomationSuite/.env"; then
    AUTH_TOKEN_VALUE="${DOTENV_TOKEN_VALUE}"
    AUTH_TOKEN_SOURCE="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
  elif read_dotenv_token "${LIB_ROOT}/chatterbox/.env"; then
    AUTH_TOKEN_VALUE="${DOTENV_TOKEN_VALUE}"
    AUTH_TOKEN_SOURCE="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
  elif read_dotenv_token "${LIB_ROOT}/alexa-skills-kit-sdk-for-java/.env"; then
    AUTH_TOKEN_VALUE="${DOTENV_TOKEN_VALUE}"
    AUTH_TOKEN_SOURCE="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
  fi
}

redact_output() {
  local text
  text="$(cat)"
  if [[ -n "${AUTH_TOKEN_VALUE}" ]]; then
    text="${text//${AUTH_TOKEN_VALUE}/[REDACTED_TOKEN]}"
  fi
  printf '%s\n' "${text}" | sed -E 's#x-access-token:[^@]+@#x-access-token:[REDACTED]@#g'
}

resolve_auth_token

echo "push-all"
echo "root: ${LIB_ROOT}"
echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "auth_source: ${AUTH_TOKEN_SOURCE}"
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

  upstream_ref="$(git -C "${repo_path}" rev-parse --abbrev-ref --symbolic-full-name "@{upstream}" 2>/dev/null || true)"
  has_upstream=0
  upstream_remote=""
  upstream_branch=""
  if [[ -n "${upstream_ref}" ]]; then
    has_upstream=1
    upstream_remote="${upstream_ref%%/*}"
    upstream_branch="${upstream_ref#*/}"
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
  elif [[ "${has_upstream}" -eq 1 ]]; then
    push_remote="${upstream_remote}"
    push_route="upstream"
  else
    push_remote="origin"
  fi

  push_branch="${branch}"
  set_upstream=0
  if [[ "${has_upstream}" -eq 1 && "${push_remote}" == "${upstream_remote}" ]]; then
    push_branch="${upstream_branch}"
  elif [[ "${has_upstream}" -eq 0 ]]; then
    set_upstream=1
  fi

  remote_url="$(git -C "${repo_path}" config --get "remote.${push_remote}.url" || true)"
  if [[ -z "${remote_url}" ]]; then
    echo "skip: missing remote URL for ${push_remote}"
    echo
    continue
  fi

  git_prefix=(git -C "${repo_path}")
  auth_mode="none"
  if [[ -n "${AUTH_TOKEN_VALUE}" ]]; then
    if [[ "${remote_url}" == https://github.com/* ]]; then
      git_prefix+=(
        -c
        "url.https://x-access-token:${AUTH_TOKEN_VALUE}@github.com/.insteadOf=https://github.com/"
      )
      auth_mode="token-rewrite"
    elif [[ "${remote_url}" == http://github.com/* ]]; then
      git_prefix+=(
        -c
        "url.http://x-access-token:${AUTH_TOKEN_VALUE}@github.com/.insteadOf=http://github.com/"
      )
      auth_mode="token-rewrite"
    fi
  fi

  echo "remote: ${push_remote}"
  echo "remote_branch: ${push_branch}"
  echo "push_route: ${push_route}"
  echo "upstream: ${upstream_ref:-<none>}"
  echo "auth_mode: ${auth_mode}"

  refspec="HEAD:${push_branch}"
  dry_cmd=("${git_prefix[@]}" push --dry-run "${push_remote}" "${refspec}")
  if [[ "${set_upstream}" -eq 1 ]]; then
    real_cmd=("${git_prefix[@]}" push -u "${push_remote}" "${refspec}")
    push_ok_label="push: ok (upstream set)"
    push_fail_label="push: failed (could not set upstream)"
  else
    real_cmd=("${git_prefix[@]}" push "${push_remote}" "${refspec}")
    push_ok_label="push: ok"
    push_fail_label="push: failed"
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
    printf '%s\n' "${dry_output}" | redact_output | sed -n '1,3p'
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
      printf '%s\n' "${real_output}" | redact_output | sed -n '1,3p'
    fi
  else
    echo "${push_fail_label}"
    printf '%s\n' "${real_output}" | redact_output | sed -n '1,3p'
  fi
  echo
done
