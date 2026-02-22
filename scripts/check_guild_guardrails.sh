#!/usr/bin/env bash
set -euo pipefail

fix_snapshots=0
emit_json_path=""

usage() {
  cat <<'USAGE'
Usage:
  scripts/check_guild_guardrails.sh [--fix-snapshots] [--emit-json <path>]

Runs Guild-related cross-repo guardrails:
1. snapshot table sync check
2. submodule integrity check
3. guild protocol lock check
4. guildtray protocol lock check
5. ARIP contract linkage check
6. ARIP protocol consistency check
7. guardrail status contract linkage check

Options:
  --fix-snapshots   Auto-fix snapshot tables before validation
  --emit-json <path>  Write machine-readable guardrail status JSON
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --fix-snapshots)
      fix_snapshots=1
      shift
      ;;
    --emit-json)
      if [[ $# -lt 2 ]]; then
        echo "error: --emit-json requires a path" >&2
        exit 1
      fi
      emit_json_path="$2"
      shift 2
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

if [[ "$fix_snapshots" -eq 1 || "${CI:-}" == "true" ]]; then
  bash scripts/check_subrepo_snapshot_sync.sh --fix
else
  bash scripts/check_subrepo_snapshot_sync.sh
fi

bash scripts/check_submodule_integrity.sh
bash scripts/check_guild_protocol_lock.sh
bash scripts/check_guildtray_protocol_lock.sh
bash scripts/check_agent_repo_interop_contract.sh
python3 scripts/validate_agent_interop_contract.py
bash scripts/check_guild_guardrails_status_contract.sh

if [[ -n "$emit_json_path" ]]; then
  branch="$(git rev-parse --abbrev-ref HEAD)"
  head_sha="$(git rev-parse HEAD)"
  generated_utc="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"

  guild_line="$(git submodule status --cached -- guild 2>/dev/null | head -n1 || true)"
  guild_sha="$(awk '{gsub(/^[-+U ]/,"",$1); print $1}' <<<"$guild_line")"
  guild_ref="$(awk '{print $3}' <<<"$guild_line" | tr -d '()')"

  lock_hub="contracts/locks/guild_hub_io_network.lock"
  lock_agent="contracts/locks/guild_agent_interop_v1.lock"
  lock_guildtray_hub="contracts/locks/guildtray_hub_io_network.lock"
  lock_guildtray_agent="contracts/locks/guildtray_agent_interop_v1.lock"

  hub_version="$(awk -F= '/^protocol_version=/{print $2; exit}' "$lock_hub" 2>/dev/null || true)"
  hub_sha="$(awk -F= '/^sha256=/{print $2; exit}' "$lock_hub" 2>/dev/null || true)"
  agent_version="$(awk -F= '/^protocol_version=/{print $2; exit}' "$lock_agent" 2>/dev/null || true)"
  agent_sha="$(awk -F= '/^sha256=/{print $2; exit}' "$lock_agent" 2>/dev/null || true)"
  guildtray_hub_version="$(awk -F= '/^protocol_version=/{print $2; exit}' "$lock_guildtray_hub" 2>/dev/null || true)"
  guildtray_hub_sha="$(awk -F= '/^sha256=/{print $2; exit}' "$lock_guildtray_hub" 2>/dev/null || true)"
  guildtray_agent_version="$(awk -F= '/^protocol_version=/{print $2; exit}' "$lock_guildtray_agent" 2>/dev/null || true)"
  guildtray_agent_sha="$(awk -F= '/^sha256=/{print $2; exit}' "$lock_guildtray_agent" 2>/dev/null || true)"

  mkdir -p "$(dirname "$emit_json_path")"
  cat >"$emit_json_path" <<EOF
{
  "schema_version": "1.0",
  "generated_utc": "$generated_utc",
  "repo": {
    "branch": "$branch",
    "head_sha": "$head_sha"
  },
  "guild": {
    "submodule_sha": "$guild_sha",
    "submodule_ref": "$guild_ref"
  },
  "protocol_locks": {
    "hub_io": {
      "version": "$hub_version",
      "sha256": "$hub_sha"
    },
    "agent_interop": {
      "version": "$agent_version",
      "sha256": "$agent_sha"
    }
  },
  "guildtray_protocol_locks": {
    "hub_io": {
      "version": "$guildtray_hub_version",
      "sha256": "$guildtray_hub_sha"
    },
    "agent_interop": {
      "version": "$guildtray_agent_version",
      "sha256": "$guildtray_agent_sha"
    }
  },
  "checks": {
    "snapshot_sync": true,
    "submodule_integrity": true,
    "guild_protocol_lock": true,
    "guildtray_protocol_lock": true,
    "arip_contract_linkage": true,
    "arip_protocol_consistency": true,
    "guardrail_status_contract": true
  }
}
EOF
  echo "wrote guardrail status JSON: $emit_json_path"
fi

echo "all guild guardrails passed"
