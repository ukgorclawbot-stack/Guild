#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_LIB_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
LIB_ROOT="${1:-${DEFAULT_LIB_ROOT}}"

token_source="none"
if [[ -n "${GITHUB_TOKEN:-}" ]]; then
  token_source="env:GITHUB_TOKEN"
elif [[ -n "${GH_TOKEN:-}" ]]; then
  token_source="env:GH_TOKEN"
elif [[ -n "${GIT_TOKEN:-}" ]]; then
  token_source="env:GIT_TOKEN"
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
