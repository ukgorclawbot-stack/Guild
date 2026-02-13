#!/usr/bin/env bash
set -euo pipefail

schema_file="contracts/schema/agent-repo-interop-envelope.v1.schema.json"
example_file="contracts/examples/agent-repo-interop-envelope.v1.example.json"
registry_file="contracts/contracts.json"
doc_file="docs/AGENT_REPO_INTEROP_PROTOCOL.md"

usage() {
  cat <<'USAGE'
Usage:
  scripts/check_agent_repo_interop_contract.sh

Validates Agent Repo Interop Protocol (ARIP) contract linkage:
1. schema and example files exist and are valid JSON
2. schema id/version expectations match
3. example aligns with required schema keys/version
4. contracts registry entry is present and consistent
5. ARIP doc references schema/example/registry entry
USAGE
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ $# -gt 0 ]]; then
  echo "error: unknown argument: $1" >&2
  usage >&2
  exit 1
fi

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$repo_root" ]]; then
  echo "error: run inside a git repository" >&2
  exit 1
fi
cd "$repo_root"

for f in "$schema_file" "$example_file" "$registry_file" "$doc_file"; do
  if [[ ! -f "$f" ]]; then
    echo "error: required file not found: $f" >&2
    exit 1
  fi
done

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 is required for JSON validation" >&2
  exit 1
fi

python3 - <<'PY'
import json
from pathlib import Path
import sys

schema_file = Path("contracts/schema/agent-repo-interop-envelope.v1.schema.json")
example_file = Path("contracts/examples/agent-repo-interop-envelope.v1.example.json")
registry_file = Path("contracts/contracts.json")
doc_file = Path("docs/AGENT_REPO_INTEROP_PROTOCOL.md")

expected_schema_id = "https://aas.local/contracts/agent-repo-interop-envelope/v1"
expected_schema_version = "0.1"
expected_registry_name = "AgentRepoInteropEnvelope"
expected_registry_version = "0.1.0"
expected_registry_file = "schema/agent-repo-interop-envelope.v1.schema.json"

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
doc_text = doc_file.read_text(encoding="utf-8")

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
for key in ["schema_version", "session_id", "agent", "workspace", "timestamps"]:
    if key not in required:
        failures.append(f"fail: schema missing required key '{key}'")

for key in ["schema_version", "session_id", "agent", "workspace", "timestamps"]:
    if key not in example:
        failures.append(f"fail: example missing key '{key}'")

if example.get("schema_version") != expected_schema_version:
    failures.append(
        f"fail: example schema_version mismatch (got={example.get('schema_version')}, expected={expected_schema_version})"
    )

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
    if entry.get("channel") != "agent-interop":
        failures.append(
            f"fail: registry channel mismatch (got={entry.get('channel')}, expected=agent-interop)"
        )

required_doc_refs = [
    "contracts/schema/agent-repo-interop-envelope.v1.schema.json",
    "contracts/examples/agent-repo-interop-envelope.v1.example.json",
    "AgentRepoInteropEnvelope",
]
for ref in required_doc_refs:
    if ref not in doc_text:
        failures.append(f"fail: ARIP doc missing required reference '{ref}'")

if failures:
    print("\n".join(failures), file=sys.stderr)
    print("agent repo interop contract check failed", file=sys.stderr)
    sys.exit(1)

print("agent repo interop contract check passed")
print(f"  schema_id={expected_schema_id}")
print(f"  schema_version={expected_schema_version}")
print(f"  registry_entry={expected_registry_name}@{expected_registry_version}")
PY
