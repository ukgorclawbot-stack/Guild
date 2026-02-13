#!/usr/bin/env bash
set -euo pipefail

fix_snapshots=0

usage() {
  cat <<'USAGE'
Usage:
  scripts/check_guild_guardrails.sh [--fix-snapshots]

Runs Guild-related cross-repo guardrails:
1. snapshot table sync check
2. submodule integrity check
3. guild protocol lock check
4. ARIP contract linkage check

Options:
  --fix-snapshots   Auto-fix snapshot tables before validation
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --fix-snapshots)
      fix_snapshots=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$repo_root" ]]; then
  echo "error: run inside a git repository" >&2
  exit 1
fi
cd "$repo_root"

if [[ "$fix_snapshots" -eq 1 ]]; then
  bash scripts/check_subrepo_snapshot_sync.sh --fix
else
  bash scripts/check_subrepo_snapshot_sync.sh
fi

bash scripts/check_submodule_integrity.sh
bash scripts/check_guild_protocol_lock.sh
bash scripts/check_agent_repo_interop_contract.sh

echo "all guild guardrails passed"
