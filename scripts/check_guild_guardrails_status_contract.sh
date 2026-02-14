#!/usr/bin/env bash
set -euo pipefail

require_artifact=0
artifact_file="artifacts/interop/guild_guardrails_status.json"

schema_file="contracts/schema/guild-guardrails-status.v1.schema.json"
example_file="contracts/examples/guild-guardrails-status.v1.example.json"
registry_file="contracts/contracts.json"
runbook_file="docs/GUILD_GUARDRAILS_RUNBOOK.md"
handoff_file="docs/HANDOFF_GUILD_SUBMODULE_PROMOTION_2026-02-13.md"

usage() {
  cat <<'USAGE'
Usage:
  scripts/check_guild_guardrails_status_contract.sh [--require-artifact] [--artifact <path>]

Validates Guild guardrail status contract linkage:
1. schema and example files exist and are valid JSON
2. schema id/version expectations match
3. example aligns with required schema keys/version
4. contracts registry entry is present and consistent
5. runbook/handoff docs reference the artifact path and publisher script
6. optional: validate generated artifact shape/content

Options:
  --require-artifact   Fail if artifact JSON file is missing
  --artifact <path>    Artifact JSON path (default: artifacts/interop/guild_guardrails_status.json)
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --require-artifact)
      require_artifact=1
      shift
      ;;
    --artifact)
      if [[ $# -lt 2 ]]; then
        echo "error: --artifact requires a path" >&2
        exit 1
      fi
      artifact_file="$2"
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

for f in "$schema_file" "$example_file" "$registry_file" "$runbook_file" "$handoff_file"; do
  if [[ ! -f "$f" ]]; then
    echo "error: required file not found: $f" >&2
    exit 1
  fi
done

if [[ "$require_artifact" -eq 1 && ! -f "$artifact_file" ]]; then
  echo "error: required artifact not found: $artifact_file" >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 is required for JSON validation" >&2
  exit 1
fi

python3 - "$artifact_file" "$require_artifact" <<'PY'
import json
from pathlib import Path
import sys

artifact_file = Path(sys.argv[1])
require_artifact = sys.argv[2] == "1"

schema_file = Path("contracts/schema/guild-guardrails-status.v1.schema.json")
example_file = Path("contracts/examples/guild-guardrails-status.v1.example.json")
registry_file = Path("contracts/contracts.json")
runbook_file = Path("docs/GUILD_GUARDRAILS_RUNBOOK.md")
handoff_file = Path("docs/HANDOFF_GUILD_SUBMODULE_PROMOTION_2026-02-13.md")

expected_schema_id = "https://aas.local/contracts/guild-guardrails-status/v1"
expected_schema_version = "1.0"
expected_registry_name = "GuildGuardrailsStatus"
expected_registry_version = "1.0.0"
expected_registry_file = "schema/guild-guardrails-status.v1.schema.json"

required_top_keys = [
    "schema_version",
    "generated_utc",
    "repo",
    "guild",
    "protocol_locks",
    "guildtray_protocol_locks",
    "checks",
]
required_check_keys = [
    "snapshot_sync",
    "submodule_integrity",
    "guild_protocol_lock",
    "guildtray_protocol_lock",
    "arip_contract_linkage",
    "arip_protocol_consistency",
    "guardrail_status_contract",
]

failures = []

def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        failures.append(f"fail: invalid JSON in {path}: {exc}")
        return {}

schema = load_json(schema_file)
example = load_json(example_file)
registry = load_json(registry_file)
runbook_text = runbook_file.read_text(encoding="utf-8")
handoff_text = handoff_file.read_text(encoding="utf-8")

if schema.get("$id") != expected_schema_id:
    failures.append(
        f"fail: schema $id mismatch in {schema_file} (got={schema.get('$id')}, expected={expected_schema_id})"
    )

schema_props = schema.get("properties", {})
schema_schema_version = (
    schema_props.get("schema_version", {}).get("const")
    if isinstance(schema_props.get("schema_version"), dict)
    else None
)
if schema_schema_version != expected_schema_version:
    failures.append(
        "fail: schema.properties.schema_version.const mismatch "
        f"(got={schema_schema_version}, expected={expected_schema_version})"
    )

required = schema.get("required", [])
for key in required_top_keys:
    if key not in required:
        failures.append(f"fail: schema missing required key '{key}'")

for key in required_top_keys:
    if key not in example:
        failures.append(f"fail: example missing key '{key}'")

if example.get("schema_version") != expected_schema_version:
    failures.append(
        f"fail: example schema_version mismatch (got={example.get('schema_version')}, expected={expected_schema_version})"
    )

example_checks = example.get("checks", {})
if not isinstance(example_checks, dict):
    failures.append("fail: example.checks is not an object")
else:
    for key in required_check_keys:
        if key not in example_checks:
            failures.append(f"fail: example.checks missing key '{key}'")

for lock_group in ["protocol_locks", "guildtray_protocol_locks"]:
    lock_obj = example.get(lock_group, {})
    if not isinstance(lock_obj, dict):
        failures.append(f"fail: example.{lock_group} is not an object")
        continue
    for lane in ["hub_io", "agent_interop"]:
        lane_obj = lock_obj.get(lane, {})
        if not isinstance(lane_obj, dict):
            failures.append(f"fail: example.{lock_group}.{lane} is not an object")
            continue
        for key in ["version", "sha256"]:
            if key not in lane_obj:
                failures.append(f"fail: example.{lock_group}.{lane} missing key '{key}'")

schemas = registry.get("schemas", [])
entry = None
for s in schemas:
    if isinstance(s, dict) and s.get("name") == expected_registry_name:
        entry = s
        break

if entry is None:
    failures.append(f"fail: registry entry '{expected_registry_name}' not found in {registry_file}")
else:
    if entry.get("version") != expected_registry_version:
        failures.append(
            f"fail: registry version mismatch (got={entry.get('version')}, expected={expected_registry_version})"
        )
    if entry.get("file") != expected_registry_file:
        failures.append(
            f"fail: registry file mismatch (got={entry.get('file')}, expected={expected_registry_file})"
        )
    if entry.get("id") != expected_schema_id:
        failures.append(
            f"fail: registry id mismatch (got={entry.get('id')}, expected={expected_schema_id})"
        )
    if entry.get("channel") != "ops":
        failures.append(
            f"fail: registry channel mismatch (got={entry.get('channel')}, expected=ops)"
        )

required_doc_refs = [
    "scripts/publish_guild_guardrails_status.sh",
    "artifacts/interop/guild_guardrails_status.json",
]
for ref in required_doc_refs:
    if ref not in runbook_text:
        failures.append(f"fail: runbook missing required reference '{ref}'")
    if ref not in handoff_text:
        failures.append(f"fail: handoff missing required reference '{ref}'")

if require_artifact:
    if artifact_file.exists():
        artifact = load_json(artifact_file)
        for key in required_top_keys:
            if key not in artifact:
                failures.append(f"fail: artifact missing key '{key}'")

        if artifact.get("schema_version") != expected_schema_version:
            failures.append(
                f"fail: artifact schema_version mismatch (got={artifact.get('schema_version')}, expected={expected_schema_version})"
            )

        artifact_checks = artifact.get("checks", {})
        if not isinstance(artifact_checks, dict):
            failures.append("fail: artifact.checks is not an object")
        else:
            for key in required_check_keys:
                if key not in artifact_checks:
                    failures.append(f"fail: artifact.checks missing key '{key}'")

        for lock_group in ["protocol_locks", "guildtray_protocol_locks"]:
            lock_obj = artifact.get(lock_group, {})
            if not isinstance(lock_obj, dict):
                failures.append(f"fail: artifact.{lock_group} is not an object")
                continue
            for lane in ["hub_io", "agent_interop"]:
                lane_obj = lock_obj.get(lane, {})
                if not isinstance(lane_obj, dict):
                    failures.append(f"fail: artifact.{lock_group}.{lane} is not an object")
                    continue
                for key in ["version", "sha256"]:
                    if key not in lane_obj:
                        failures.append(f"fail: artifact.{lock_group}.{lane} missing key '{key}'")
    else:
        failures.append(f"fail: required artifact missing: {artifact_file}")

if failures:
    print("\n".join(failures), file=sys.stderr)
    print("guild guardrails status contract check failed", file=sys.stderr)
    sys.exit(1)

print("guild guardrails status contract check passed")
print(f"  schema_id={expected_schema_id}")
print(f"  schema_version={expected_schema_version}")
print(f"  registry_entry={expected_registry_name}@{expected_registry_version}")
print(f"  artifact={artifact_file} ({'present' if artifact_file.exists() else 'not present'})")
PY
