#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_LIB_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
LIB_ROOT="${1:-${DEFAULT_LIB_ROOT}}"

DOTENV_TOKEN_KEY=""
DOTENV_TOKEN_VALUE=""
DOTENV_TOKEN_FILE=""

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
    if [[ -z "${val}" ]]; then
      continue
    fi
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

token_source="none"
if [[ -n "${GITHUB_TOKEN:-}" ]]; then
  token_source="env:GITHUB_TOKEN"
elif [[ -n "${GH_TOKEN:-}" ]]; then
  token_source="env:GH_TOKEN"
elif [[ -n "${GIT_TOKEN:-}" ]]; then
  token_source="env:GIT_TOKEN"
elif read_dotenv_token "${LIB_ROOT}/.env"; then
  token_source="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
elif read_dotenv_token "${LIB_ROOT}/AaroneousAutomationSuite/.env"; then
  token_source="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
elif read_dotenv_token "${LIB_ROOT}/chatterbox/.env"; then
  token_source="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
elif read_dotenv_token "${LIB_ROOT}/alexa-skills-kit-sdk-for-java/.env"; then
  token_source="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
elif printf "protocol=https\nhost=github.com\n\n" | git credential fill >/dev/null 2>&1; then
  token_source="git-credential-helper"
fi

echo "auth-preflight"
echo "root: ${LIB_ROOT}"
echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "github_auth_source: ${token_source}"

if [[ "${token_source}" == "none" ]]; then
  echo "github_auth_ready: no"
  exit 2
fi

echo "github_auth_ready: yes"
