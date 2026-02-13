#!/usr/bin/env bash
set -euo pipefail

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$repo_root" ]]; then
  echo "error: run inside a git repository" >&2
  exit 1
fi

cd "$repo_root"
exec bash scripts/check_subrepo_snapshot_sync.sh --fix "$@"
