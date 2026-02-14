#!/usr/bin/env bash
set -euo pipefail

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$repo_root" ]]; then
  echo "error: run inside a git repository" >&2
  exit 1
fi

cd "$repo_root"
bash scripts/check_guild_guardrails.sh --emit-json artifacts/interop/guild_guardrails_status.json "$@"
