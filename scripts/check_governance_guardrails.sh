#!/usr/bin/env bash
set -euo pipefail

emit_json_path=""
strict_capabilities=0
max_unmapped=-1
fail_on_duplicates=0
strict_paths=1
enforce_ratchet=0
ratchet_wave_id=""
enforce_single_writer=0
single_writer_custom=0
single_writer_capabilities=("game.command")
lifecycle_change_guard=1
architecture_boundary_check=1
merlin_port_lane_check=1
merlin_scheduler_health_check=1
runtime_blocked_gate_check=1
enforce_runtime_blocked=0
dependency_boundary_check=1
ownership_map_check=1
pointer_integrity_check=1
enforce_dependency_boundary=1
enforce_ownership_map=0
enforce_pointer_integrity=0

_runtime_blocked_env="${AAS_ENFORCE_RUNTIME_BLOCKED_GATE:-0}"
case "${_runtime_blocked_env,,}" in
  1|true|yes|on)
    enforce_runtime_blocked=1
    ;;
esac

_ownership_map_env="${AAS_ENFORCE_OWNERSHIP_MAP_CHECK:-0}"
case "${_ownership_map_env,,}" in
  1|true|yes|on)
    enforce_ownership_map=1
    ;;
esac

_pointer_integrity_env="${AAS_ENFORCE_POINTER_INTEGRITY_CHECK:-0}"
case "${_pointer_integrity_env,,}" in
  1|true|yes|on)
    enforce_pointer_integrity=1
    ;;
esac

_dependency_boundary_env="${AAS_ENFORCE_DEPENDENCY_BOUNDARY:-1}"
case "${_dependency_boundary_env,,}" in
  1|true|yes|on)
    enforce_dependency_boundary=1
    ;;
  0|false|no|off)
    enforce_dependency_boundary=0
    ;;
esac

usage() {
  cat <<'USAGE'
Usage:
  scripts/check_governance_guardrails.sh [options]

Validates governance baselines:
1. component registry integrity (required)
2. capability naming drift report (non-blocking by default)
3. next-agent prompt block validation (required)
4. step-back fallback playbook bundle validation (required)
5. host-control policy pack schema validation (required)
6. salvage manifest contract validation (required)
7. Library consumption contract validation (required)
8. capability ratchet evaluation (report-only by default)
9. single-writer capability ownership check (warn by default)
10. lifecycle change guard for component maturity fields (required)
11. architecture boundary guard (no new violations)
12. Merlin port-lane policy guard (required)
13. Merlin live-proof scheduler health (report-only)
14. runtime-blocked gate from subcomponent cycle audit (report-only by default)
15. dependency boundary ratchet validation (required)
16. ownership surface map validation (report-only by default)
17. Library pointer integrity validation (report-only by default)

Options:
  --emit-json <path>          Write summary status JSON.
  --strict-capabilities       Fail on capability drift checks.
  --max-unmapped <n>          Max allowed unmapped non-canonical capabilities.
  --fail-on-duplicates        Fail if duplicate capability ownership exists.
  --no-strict-paths           Disable strict repo_path existence checks.
  --enforce-ratchet           Fail when ratchet thresholds are missed.
  --ratchet-wave-id <id>      Evaluate a specific ratchet wave id.
  --single-writer-capability <name>
                               Capability to validate as single-writer (repeatable;
                               default: game.command).
  --enforce-single-writer     Fail when single-writer check reports violations.
  --no-lifecycle-change-guard Disable lifecycle change guard validation.
  --no-architecture-boundary-check
                               Disable architecture boundary guard validation.
  --no-merlin-port-lane-check Disable Merlin port-lane policy validation.
  --no-merlin-scheduler-health-check
                               Disable Merlin scheduler health report check.
  --enforce-runtime-blocked   Enforce runtime-blocked gate (fails if cycle audit
                               reports active Merlin runtime blockers).
  --no-runtime-blocked-gate-check
                               Disable runtime-blocked gate status evaluation.
   --no-dependency-boundary-check
                                Disable dependency boundary ratchet validation.
   --enforce-dependency-boundary
                                Fail when dependency boundary check reports violations.
   --report-only-dependency-boundary
                                Keep dependency boundary check non-blocking.
   --no-ownership-map-check    Disable ownership map validation.
   --enforce-ownership-map     Fail when ownership map validation reports errors.
   --no-pointer-integrity-check
                                Disable Library pointer integrity validation.
   --enforce-pointer-integrity Fail when pointer integrity validation reports errors.
Env:
  AAS_ENFORCE_RUNTIME_BLOCKED_GATE=1
                                Enable runtime-blocked enforcement by default.
  AAS_ENFORCE_DEPENDENCY_BOUNDARY=1|0
                                Enable (1) or disable (0) dependency boundary enforcement.
  AAS_ENFORCE_OWNERSHIP_MAP_CHECK=1
                                Enable ownership map enforcement by default.
  AAS_ENFORCE_POINTER_INTEGRITY_CHECK=1
                                Enable pointer integrity enforcement by default.
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --emit-json)
      if [[ $# -lt 2 ]]; then
        echo "error: --emit-json requires a path" >&2
        exit 1
      fi
      emit_json_path="$2"
      shift 2
      ;;
    --strict-capabilities)
      strict_capabilities=1
      shift
      ;;
    --max-unmapped)
      if [[ $# -lt 2 ]]; then
        echo "error: --max-unmapped requires a value" >&2
        exit 1
      fi
      max_unmapped="$2"
      shift 2
      ;;
    --fail-on-duplicates)
      fail_on_duplicates=1
      shift
      ;;
    --no-strict-paths)
      strict_paths=0
      shift
      ;;
    --enforce-ratchet)
      enforce_ratchet=1
      shift
      ;;
    --ratchet-wave-id)
      if [[ $# -lt 2 ]]; then
        echo "error: --ratchet-wave-id requires a value" >&2
        exit 1
      fi
      ratchet_wave_id="$2"
      shift 2
      ;;
    --single-writer-capability)
      if [[ $# -lt 2 ]]; then
        echo "error: --single-writer-capability requires a value" >&2
        exit 1
      fi
      if [[ "$single_writer_custom" -eq 0 ]]; then
        single_writer_capabilities=()
        single_writer_custom=1
      fi
      single_writer_capabilities+=("$2")
      shift 2
      ;;
    --enforce-single-writer)
      enforce_single_writer=1
      shift
      ;;
    --no-lifecycle-change-guard)
      lifecycle_change_guard=0
      shift
      ;;
    --no-architecture-boundary-check)
      architecture_boundary_check=0
      shift
      ;;
    --no-merlin-port-lane-check)
      merlin_port_lane_check=0
      shift
      ;;
    --no-merlin-scheduler-health-check)
      merlin_scheduler_health_check=0
      shift
      ;;
    --enforce-runtime-blocked)
      enforce_runtime_blocked=1
      shift
      ;;
    --no-runtime-blocked-gate-check)
      runtime_blocked_gate_check=0
      shift
      ;;
    --no-dependency-boundary-check)
      dependency_boundary_check=0
      shift
      ;;
    --enforce-dependency-boundary)
      enforce_dependency_boundary=1
      shift
      ;;
    --report-only-dependency-boundary)
      enforce_dependency_boundary=0
      shift
      ;;
    --no-ownership-map-check)
      ownership_map_check=0
      shift
      ;;
    --enforce-ownership-map)
      enforce_ownership_map=1
      shift
      ;;
    --no-pointer-integrity-check)
      pointer_integrity_check=0
      shift
      ;;
    --enforce-pointer-integrity)
      enforce_pointer_integrity=1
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

if [[ "$strict_capabilities" -eq 1 ]]; then
  if [[ "$max_unmapped" -lt 0 ]]; then
    max_unmapped=0
  fi
  if [[ "$fail_on_duplicates" -eq 0 ]]; then
    fail_on_duplicates=1
  fi
fi

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$repo_root" ]]; then
  echo "error: run inside a git repository" >&2
  exit 1
fi
cd "$repo_root"

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 is required for governance guardrails" >&2
  exit 1
fi

diagnostics_dir="artifacts/diagnostics"
mkdir -p "$diagnostics_dir"

required_scripts=(
  "scripts/governance/validate_component_registry.py"
  "scripts/governance/validate_capability_naming.py"
  "scripts/governance/validate_next_agent_prompt_block.py"
  "scripts/governance/validate_step_back_playbooks.py"
  "scripts/governance/validate_host_control_policy_packs.py"
  "scripts/governance/validate_salvage_manifests.py"
  "scripts/validate_library_consumption_contract.py"
  "scripts/governance/validate_merlin_port_lane_policy.py"
  "scripts/governance/evaluate_capability_ratchet.py"
  "scripts/governance/check_single_writer_capability.py"
  "scripts/governance/validate_lifecycle_change_guard.py"
  "scripts/governance/validate_dependency_boundaries.py"
  "scripts/governance/validate_ownership_map.py"
  "scripts/governance/validate_pointer_integrity.py"
  "scripts/governance/build_runtime_blocked_gate_status.py"
)

missing_scripts=()
for script_path in "${required_scripts[@]}"; do
  if [[ ! -f "$script_path" ]]; then
    missing_scripts+=("$script_path")
  fi
done

if [[ ${#missing_scripts[@]} -gt 0 ]]; then
  echo "[WARN] governance guardrails: skipping extended checks; missing scripts:" >&2
  for script_path in "${missing_scripts[@]}"; do
    echo "  - $script_path" >&2
  done

  if [[ -n "$emit_json_path" ]]; then
    python3 - <<'PY' "$emit_json_path" "${missing_scripts[@]}"
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

emit_path = Path(sys.argv[1])
missing = list(sys.argv[2:])
payload = {
    "schema_version": "1.0",
    "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "status": "ok",
    "skipped_extended_checks": True,
    "warnings": ["required governance scripts missing in this checkout"],
    "missing_scripts": missing,
}
emit_path.parent.mkdir(parents=True, exist_ok=True)
emit_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote governance status JSON: {emit_path}")
PY
  fi

  exit 0
fi

component_report="$diagnostics_dir/governance_component_registry_validation.json"
capability_report="$diagnostics_dir/governance_capability_naming_validation.json"
next_agent_report="$diagnostics_dir/governance_next_agent_prompt_validation.json"
ratchet_report="$diagnostics_dir/governance_capability_ratchet_status.json"
single_writer_report="$diagnostics_dir/single_writer_capability_status.json"
lifecycle_change_report="$diagnostics_dir/governance_lifecycle_change_guard.json"
architecture_boundary_report="$diagnostics_dir/governance_architecture_boundary_status.json"
lifecycle_baseline_cache="$diagnostics_dir/governance_lifecycle_baseline_components.json"
step_back_playbook_report="$diagnostics_dir/step_back_playbook_validation.json"
host_policy_pack_report="$diagnostics_dir/host_control_policy_pack_validation.json"
salvage_manifest_report="$diagnostics_dir/salvage_manifest_validation.json"
library_consumption_report="$diagnostics_dir/library_consumption_contract_status.json"
merlin_port_lane_report="$diagnostics_dir/merlin_port_lane_policy_status.json"
merlin_scheduler_health_report="$diagnostics_dir/merlin_live_proof_scheduler_health.json"
runtime_blocked_gate_report="$diagnostics_dir/subcomponent_runtime_blocked_gate_status.json"
dependency_boundary_report="$diagnostics_dir/dependency_boundary_status.json"
ownership_map_report="$diagnostics_dir/ownership_map_status.json"
pointer_integrity_report="$diagnostics_dir/pointer_integrity_status.json"
component_tmp="$(mktemp "$diagnostics_dir/governance_component_registry_validation.tmp.XXXXXX.json")"
capability_tmp="$(mktemp "$diagnostics_dir/governance_capability_naming_validation.tmp.XXXXXX.json")"
next_agent_tmp="$(mktemp "$diagnostics_dir/governance_next_agent_prompt_validation.tmp.XXXXXX.json")"
ratchet_tmp="$(mktemp "$diagnostics_dir/governance_capability_ratchet_status.tmp.XXXXXX.json")"
step_back_playbook_tmp="$(mktemp "$diagnostics_dir/step_back_playbook_validation.tmp.XXXXXX.json")"
host_policy_pack_tmp="$(mktemp "$diagnostics_dir/host_control_policy_pack_validation.tmp.XXXXXX.json")"
salvage_manifest_tmp="$(mktemp "$diagnostics_dir/salvage_manifest_validation.tmp.XXXXXX.json")"
library_consumption_tmp="$(mktemp "$diagnostics_dir/library_consumption_contract_status.tmp.XXXXXX.json")"
merlin_port_lane_tmp="$(mktemp "$diagnostics_dir/merlin_port_lane_policy_status.tmp.XXXXXX.json")"
merlin_scheduler_health_tmp="$(mktemp "$diagnostics_dir/merlin_live_proof_scheduler_health.tmp.XXXXXX.json")"
runtime_blocked_gate_tmp="$(mktemp "$diagnostics_dir/subcomponent_runtime_blocked_gate_status.tmp.XXXXXX.json")"
single_writer_tmp="$(mktemp "$diagnostics_dir/single_writer_capability_status.tmp.XXXXXX.json")"
lifecycle_change_tmp="$(mktemp "$diagnostics_dir/governance_lifecycle_change_guard.tmp.XXXXXX.json")"
architecture_boundary_tmp="$(mktemp "$diagnostics_dir/governance_architecture_boundary_status.tmp.XXXXXX.json")"
dependency_boundary_tmp="$(mktemp "$diagnostics_dir/dependency_boundary_status.tmp.XXXXXX.json")"
ownership_map_tmp="$(mktemp "$diagnostics_dir/ownership_map_status.tmp.XXXXXX.json")"
pointer_integrity_tmp="$(mktemp "$diagnostics_dir/pointer_integrity_status.tmp.XXXXXX.json")"

cleanup_tmp() {
  rm -f "$component_tmp" "$capability_tmp" "$next_agent_tmp" "$ratchet_tmp" "$step_back_playbook_tmp" "$host_policy_pack_tmp" "$salvage_manifest_tmp" "$library_consumption_tmp" "$merlin_port_lane_tmp" "$merlin_scheduler_health_tmp" "$runtime_blocked_gate_tmp" "$single_writer_tmp" "$lifecycle_change_tmp" "$architecture_boundary_tmp" "$dependency_boundary_tmp" "$ownership_map_tmp" "$pointer_integrity_tmp" 2>/dev/null || true
}
trap cleanup_tmp EXIT

component_args=(
  "scripts/governance/validate_component_registry.py"
  "--json-out" "$component_tmp"
)
if [[ "$strict_paths" -eq 1 ]]; then
  component_args+=("--strict-paths")
fi

merlin_scheduler_health_exit=0
if [[ "$merlin_scheduler_health_check" -eq 1 ]]; then
  merlin_scheduler_health_args=(
    "scripts/governance/check_merlin_live_proof_scheduler_health.py"
    "--log-path" "artifacts/automation/merlin_live_proof_suite_scheduler.log"
    "--max-age-minutes" "90"
    "--report-only"
    "--json-out" "$merlin_scheduler_health_tmp"
  )
  python3 "${merlin_scheduler_health_args[@]}" || merlin_scheduler_health_exit=$?
  if [[ -f "$merlin_scheduler_health_tmp" ]]; then
    mv "$merlin_scheduler_health_tmp" "$merlin_scheduler_health_report"
  fi
else
  python3 - <<'PY' "$merlin_scheduler_health_report"
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
payload = {
    "schema_version": "aas.merlin.live_proof_scheduler_health.v1",
    "generated_at_utc": None,
    "warnings": ["merlin scheduler health check disabled"],
    "status": "ok",
    "ok": True,
    "reasons": [],
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote merlin scheduler health status: {path}")
PY
fi

component_exit=0
python3 "${component_args[@]}" || component_exit=$?
if [[ -f "$component_tmp" ]]; then
  mv "$component_tmp" "$component_report"
fi
if [[ "$component_exit" -ne 0 ]]; then
  exit "$component_exit"
fi

capability_args=(
  "scripts/governance/validate_capability_naming.py"
  "--json-out" "$capability_tmp"
)

if [[ "$strict_capabilities" -eq 1 ]]; then
  capability_args+=("--max-unmapped" "$max_unmapped")
  if [[ "$fail_on_duplicates" -eq 1 ]]; then
    capability_args+=("--fail-on-duplicates")
  fi
fi

capability_exit=0
python3 "${capability_args[@]}" || capability_exit=$?
if [[ -f "$capability_tmp" ]]; then
  mv "$capability_tmp" "$capability_report"
fi

next_agent_args=(
  "scripts/governance/validate_next_agent_prompt_block.py"
  "--require-files"
  "--json-out" "$next_agent_tmp"
)

next_agent_exit=0
python3 "${next_agent_args[@]}" || next_agent_exit=$?
if [[ -f "$next_agent_tmp" ]]; then
  mv "$next_agent_tmp" "$next_agent_report"
fi

step_back_playbook_args=(
  "scripts/governance/validate_step_back_playbooks.py"
  "--json-out" "$step_back_playbook_tmp"
)

step_back_playbook_exit=0
python3 "${step_back_playbook_args[@]}" || step_back_playbook_exit=$?
if [[ -f "$step_back_playbook_tmp" ]]; then
  mv "$step_back_playbook_tmp" "$step_back_playbook_report"
fi
if [[ "$step_back_playbook_exit" -ne 0 ]]; then
  exit "$step_back_playbook_exit"
fi

host_policy_pack_args=(
  "scripts/governance/validate_host_control_policy_packs.py"
  "--policy-packs" "scripts/governance/host_control_policy_packs.json"
  "--schema" "scripts/governance/schemas/host_control_policy_packs.schema.json"
  "--json-out" "$host_policy_pack_tmp"
)

host_policy_pack_exit=0
python3 "${host_policy_pack_args[@]}" || host_policy_pack_exit=$?
if [[ -f "$host_policy_pack_tmp" ]]; then
  mv "$host_policy_pack_tmp" "$host_policy_pack_report"
fi
if [[ "$host_policy_pack_exit" -ne 0 ]]; then
  exit "$host_policy_pack_exit"
fi

salvage_manifest_args=(
  "scripts/governance/validate_salvage_manifests.py"
  "--manifests" "scripts/governance/salvage_manifests.json"
  "--schema" "scripts/governance/schemas/salvage_manifests.schema.json"
  "--json-out" "$salvage_manifest_tmp"
)

salvage_manifest_exit=0
python3 "${salvage_manifest_args[@]}" || salvage_manifest_exit=$?
if [[ -f "$salvage_manifest_tmp" ]]; then
  mv "$salvage_manifest_tmp" "$salvage_manifest_report"
fi
if [[ "$salvage_manifest_exit" -ne 0 ]]; then
  exit "$salvage_manifest_exit"
fi

library_consumption_args=(
  "scripts/validate_library_consumption_contract.py"
  "--repo-root" "$repo_root"
  "--json-out" "$library_consumption_tmp"
)

library_consumption_exit=0
python3 "${library_consumption_args[@]}" || library_consumption_exit=$?
if [[ -f "$library_consumption_tmp" ]]; then
  mv "$library_consumption_tmp" "$library_consumption_report"
fi
if [[ "$library_consumption_exit" -ne 0 ]]; then
  exit "$library_consumption_exit"
fi

ownership_map_exit=0
if [[ "$ownership_map_check" -eq 1 ]]; then
  ownership_map_args=(
    "scripts/governance/validate_ownership_map.py"
    "--repo-root" "$repo_root"
    "--map" "config/governance/ownership_map.json"
    "--json-out" "$ownership_map_tmp"
  )
  if [[ "$enforce_ownership_map" -eq 0 ]]; then
    ownership_map_args+=("--report-only")
  fi
  python3 "${ownership_map_args[@]}" || ownership_map_exit=$?
  if [[ -f "$ownership_map_tmp" ]]; then
    mv "$ownership_map_tmp" "$ownership_map_report"
  fi
else
  python3 - <<'PY' "$ownership_map_report"
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
payload = {
    "schemaName": "OwnershipSurfaceMapStatus",
    "schemaVersion": "1.0.0",
    "warnings": ["ownership map check disabled"],
    "errors": [],
    "ok": True,
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote ownership map status: {path}")
PY
fi
if [[ ! -f "$ownership_map_report" ]]; then
  python3 - <<'PY' "$ownership_map_report" "$ownership_map_exit"
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
exit_code = int(sys.argv[2])
payload = {
    "schemaName": "OwnershipSurfaceMapStatus",
    "schemaVersion": "1.0.0",
    "warnings": [f"ownership map validator produced no report (exit={exit_code})"],
    "errors": ["ownership_map_report_missing"],
    "ok": False,
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote ownership map fallback status: {path}")
PY
fi

pointer_integrity_exit=0
if [[ "$pointer_integrity_check" -eq 1 ]]; then
  pointer_integrity_args=(
    "scripts/governance/validate_pointer_integrity.py"
    "--repo-root" "$repo_root"
    "--json-out" "$pointer_integrity_tmp"
  )
  if [[ "$enforce_pointer_integrity" -eq 0 ]]; then
    pointer_integrity_args+=("--report-only")
  fi
  python3 "${pointer_integrity_args[@]}" || pointer_integrity_exit=$?
  if [[ -f "$pointer_integrity_tmp" ]]; then
    mv "$pointer_integrity_tmp" "$pointer_integrity_report"
  fi
else
  python3 - <<'PY' "$pointer_integrity_report"
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
payload = {
    "schemaName": "PointerIntegrityStatus",
    "schemaVersion": "1.0.0",
    "warnings": ["pointer integrity check disabled"],
    "errors": [],
    "ok": True,
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote pointer integrity status: {path}")
PY
fi
if [[ ! -f "$pointer_integrity_report" ]]; then
  python3 - <<'PY' "$pointer_integrity_report" "$pointer_integrity_exit"
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
exit_code = int(sys.argv[2])
payload = {
    "schemaName": "PointerIntegrityStatus",
    "schemaVersion": "1.0.0",
    "warnings": [f"pointer integrity validator produced no report (exit={exit_code})"],
    "errors": ["pointer_integrity_report_missing"],
    "ok": False,
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote pointer integrity fallback status: {path}")
PY
fi

merlin_port_lane_exit=0
if [[ "$merlin_port_lane_check" -eq 1 ]]; then
  merlin_port_lane_args=(
    "scripts/governance/validate_merlin_port_lane_policy.py"
    "--repo-root" "$repo_root"
    "--json-out" "$merlin_port_lane_tmp"
  )
  python3 "${merlin_port_lane_args[@]}" || merlin_port_lane_exit=$?
  if [[ -f "$merlin_port_lane_tmp" ]]; then
    mv "$merlin_port_lane_tmp" "$merlin_port_lane_report"
  fi
else
  python3 - <<'PY' "$merlin_port_lane_report"
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
payload = {
    "schema_version": "aas.merlin.port_lane_policy_status.v1",
    "generated_at_utc": None,
    "warnings": ["merlin port lane policy check disabled"],
    "errors": [],
    "ok": True,
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote merlin port lane policy status: {path}")
PY
fi

ratchet_args=(
  "scripts/governance/evaluate_capability_ratchet.py"
  "--report" "$capability_report"
  "--json-out" "$ratchet_tmp"
)
if [[ -n "$ratchet_wave_id" ]]; then
  ratchet_args+=("--wave-id" "$ratchet_wave_id")
fi
if [[ "$enforce_ratchet" -eq 0 ]]; then
  ratchet_args+=("--report-only")
fi

ratchet_exit=0
python3 "${ratchet_args[@]}" || ratchet_exit=$?
if [[ -f "$ratchet_tmp" ]]; then
  mv "$ratchet_tmp" "$ratchet_report"
fi

single_writer_args=(
  "scripts/governance/check_single_writer_capability.py"
  "--repo-root" "$repo_root"
  "--json-out" "$single_writer_tmp"
  "--markdown-out" "docs/planning/CHIMERA_V2_SINGLE_WRITER_STATUS_LATEST.md"
)
for capability in "${single_writer_capabilities[@]}"; do
  single_writer_args+=("--capability" "$capability")
done
if [[ "$enforce_single_writer" -eq 1 ]]; then
  single_writer_args+=("--strict")
fi

single_writer_exit=0
python3 "${single_writer_args[@]}" || single_writer_exit=$?
if [[ -f "$single_writer_tmp" ]]; then
  mv "$single_writer_tmp" "$single_writer_report"
fi

lifecycle_change_exit=0
if [[ "$lifecycle_change_guard" -eq 1 ]]; then
  lifecycle_change_args=(
    "scripts/governance/validate_lifecycle_change_guard.py"
    "--repo-root" "$repo_root"
    "--registry" "config/governance/components.json"
    "--json-out" "$lifecycle_change_tmp"
  )

  if ! git cat-file -e "HEAD:config/governance/components.json" >/dev/null 2>&1; then
    if [[ ! -f "$lifecycle_baseline_cache" ]]; then
      cp "config/governance/components.json" "$lifecycle_baseline_cache"
      echo "lifecycle-change-guard: seeded local baseline cache at $lifecycle_baseline_cache"
    fi
    lifecycle_change_args+=("--base-registry" "$lifecycle_baseline_cache")
  fi

  python3 "${lifecycle_change_args[@]}" || lifecycle_change_exit=$?
  if [[ -f "$lifecycle_change_tmp" ]]; then
    mv "$lifecycle_change_tmp" "$lifecycle_change_report"
  fi
else
  python3 - <<'PY' "$lifecycle_change_report"
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
payload = {
    "schemaName": "LifecycleChangeGuard",
    "schemaVersion": "1.0.0",
    "checked": 0,
    "warnings": ["lifecycle change guard disabled"],
    "violations": [],
    "ok": True,
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote lifecycle change guard status: {path}")
PY
fi

architecture_boundary_exit=0
if [[ "$architecture_boundary_check" -eq 1 ]]; then
  architecture_boundary_args=(
    "scripts/check_architecture_boundaries.py"
    "--repo-root" "$repo_root"
    "--baseline" "scripts/architecture/boundary_baseline.json"
    "--fail-on-new"
    "--json-out" "$architecture_boundary_tmp"
  )
  python3 "${architecture_boundary_args[@]}" || architecture_boundary_exit=$?
  if [[ -f "$architecture_boundary_tmp" ]]; then
    mv "$architecture_boundary_tmp" "$architecture_boundary_report"
  fi
else
  python3 - <<'PY' "$architecture_boundary_report"
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
payload = {
    "schemaName": "ArchitectureBoundaryStatus",
    "schemaVersion": "1.0.0",
    "violationCount": 0,
    "newViolationCount": 0,
    "violations": [],
    "newViolations": [],
    "ok": True,
    "warnings": ["architecture boundary check disabled"],
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote architecture boundary status: {path}")
PY
fi

dependency_boundary_exit=0
if [[ "$dependency_boundary_check" -eq 1 ]]; then
  dependency_boundary_args=(
    "scripts/governance/validate_dependency_boundaries.py"
    "--repo-root" "$repo_root"
    "--policy" "config/governance/dependency_boundary_policy.json"
    "--baseline" "config/governance/dependency_boundary_baseline.json"
    "--json-out" "$dependency_boundary_tmp"
  )
  if [[ "$enforce_dependency_boundary" -eq 0 ]]; then
    dependency_boundary_args+=("--no-enforce-baseline")
  fi
  python3 "${dependency_boundary_args[@]}" || dependency_boundary_exit=$?
  if [[ -f "$dependency_boundary_tmp" ]]; then
    mv "$dependency_boundary_tmp" "$dependency_boundary_report"
  fi
else
  python3 - <<'PY' "$dependency_boundary_report"
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
payload = {
    "schema_version": "1.0",
    "generated_utc": None,
    "warnings": ["dependency boundary check disabled"],
    "violation_count": 0,
    "baseline": {"present": False, "new_violation_count": 0, "resolved_violation_count": 0},
    "ok": True,
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote dependency boundary status: {path}")
PY
fi

runtime_blocked_gate_exit=0
if [[ "$runtime_blocked_gate_check" -eq 1 ]]; then
  runtime_blocked_gate_args=(
    "scripts/governance/run_subcomponent_cycle_audit.py"
    "--json-out" "artifacts/diagnostics/subcomponent_cycle_audit_latest.json"
    "--markdown-out" "docs/planning/SUBCOMPONENT_CYCLE_AUDIT_LATEST.md"
  )
  if [[ "$enforce_runtime_blocked" -eq 1 ]]; then
    runtime_blocked_gate_args+=("--fail-on-runtime-blocked")
  fi
  python3 "${runtime_blocked_gate_args[@]}" || runtime_blocked_gate_exit=$?

  runtime_blocked_gate_status_args=(
    "scripts/governance/build_runtime_blocked_gate_status.py"
    "--out" "$runtime_blocked_gate_tmp"
    "--audit" "artifacts/diagnostics/subcomponent_cycle_audit_latest.json"
    "--gate-exit" "$runtime_blocked_gate_exit"
  )
  if [[ "$enforce_runtime_blocked" -eq 1 ]]; then
    runtime_blocked_gate_status_args+=("--enforced")
  fi
  python3 "${runtime_blocked_gate_status_args[@]}"
  if [[ -f "$runtime_blocked_gate_tmp" ]]; then
    mv "$runtime_blocked_gate_tmp" "$runtime_blocked_gate_report"
  fi
else
  python3 "scripts/governance/build_runtime_blocked_gate_status.py" \
    --out "$runtime_blocked_gate_report" \
    --audit "artifacts/diagnostics/subcomponent_cycle_audit_latest.json" \
    --disabled
fi

if [[ -n "$emit_json_path" ]]; then
  branch="$(git rev-parse --abbrev-ref HEAD)"
  head_sha="$(git rev-parse HEAD)"
  generated_utc="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
  single_writer_capabilities_csv="$(IFS=,; echo "${single_writer_capabilities[*]}")"

  python3 - <<'PY' "$component_report" "$capability_report" "$next_agent_report" "$step_back_playbook_report" "$host_policy_pack_report" "$salvage_manifest_report" "$library_consumption_report" "$merlin_port_lane_report" "$merlin_scheduler_health_report" "$runtime_blocked_gate_report" "$ratchet_report" "$single_writer_report" "$lifecycle_change_report" "$architecture_boundary_report" "$dependency_boundary_report" "$ownership_map_report" "$pointer_integrity_report" "$emit_json_path" "$generated_utc" "$branch" "$head_sha" "$strict_capabilities" "$max_unmapped" "$fail_on_duplicates" "$strict_paths" "$enforce_ratchet" "$ratchet_wave_id" "$enforce_single_writer" "$single_writer_capabilities_csv" "$lifecycle_change_guard" "$architecture_boundary_check" "$dependency_boundary_check" "$merlin_port_lane_check" "$merlin_scheduler_health_check" "$runtime_blocked_gate_check" "$enforce_runtime_blocked" "$enforce_dependency_boundary" "$ownership_map_check" "$pointer_integrity_check" "$enforce_ownership_map" "$enforce_pointer_integrity"
import json
from pathlib import Path
import sys

component_report = Path(sys.argv[1])
capability_report = Path(sys.argv[2])
next_agent_report = Path(sys.argv[3])
step_back_playbook_report = Path(sys.argv[4])
host_policy_pack_report = Path(sys.argv[5])
salvage_manifest_report = Path(sys.argv[6])
library_consumption_report = Path(sys.argv[7])
merlin_port_lane_report = Path(sys.argv[8])
merlin_scheduler_health_report = Path(sys.argv[9])
runtime_blocked_gate_report = Path(sys.argv[10])
ratchet_report = Path(sys.argv[11])
single_writer_report = Path(sys.argv[12])
lifecycle_change_report = Path(sys.argv[13])
architecture_boundary_report = Path(sys.argv[14])
dependency_boundary_report = Path(sys.argv[15])
ownership_map_report = Path(sys.argv[16])
pointer_integrity_report = Path(sys.argv[17])
emit_json_path = Path(sys.argv[18])
generated_utc = sys.argv[19]
branch = sys.argv[20]
head_sha = sys.argv[21]
strict_capabilities = bool(int(sys.argv[22]))
max_unmapped = int(sys.argv[23])
fail_on_duplicates = bool(int(sys.argv[24]))
strict_paths = bool(int(sys.argv[25]))
enforce_ratchet = bool(int(sys.argv[26]))
ratchet_wave_id = str(sys.argv[27] or "")
enforce_single_writer = bool(int(sys.argv[28]))
single_writer_capabilities = [item for item in str(sys.argv[29]).split(",") if item]
lifecycle_change_guard = bool(int(sys.argv[30]))
architecture_boundary_check = bool(int(sys.argv[31]))
dependency_boundary_check = bool(int(sys.argv[32]))
merlin_port_lane_check = bool(int(sys.argv[33]))
merlin_scheduler_health_check = bool(int(sys.argv[34]))
runtime_blocked_gate_check = bool(int(sys.argv[35]))
enforce_runtime_blocked = bool(int(sys.argv[36]))
enforce_dependency_boundary = bool(int(sys.argv[37]))
ownership_map_check = bool(int(sys.argv[38]))
pointer_integrity_check = bool(int(sys.argv[39]))
enforce_ownership_map = bool(int(sys.argv[40]))
enforce_pointer_integrity = bool(int(sys.argv[41]))

component = json.loads(component_report.read_text(encoding="utf-8"))
capability = json.loads(capability_report.read_text(encoding="utf-8"))
next_agent = json.loads(next_agent_report.read_text(encoding="utf-8"))
step_back_playbook = json.loads(step_back_playbook_report.read_text(encoding="utf-8"))
host_policy_pack = json.loads(host_policy_pack_report.read_text(encoding="utf-8"))
salvage_manifest = json.loads(salvage_manifest_report.read_text(encoding="utf-8"))
library_consumption = json.loads(library_consumption_report.read_text(encoding="utf-8"))
merlin_port_lane = json.loads(merlin_port_lane_report.read_text(encoding="utf-8"))
merlin_scheduler_health = json.loads(merlin_scheduler_health_report.read_text(encoding="utf-8"))
runtime_blocked_gate = json.loads(runtime_blocked_gate_report.read_text(encoding="utf-8"))
ratchet = json.loads(ratchet_report.read_text(encoding="utf-8"))
single_writer = json.loads(single_writer_report.read_text(encoding="utf-8"))
lifecycle_change = json.loads(lifecycle_change_report.read_text(encoding="utf-8"))
architecture_boundary = json.loads(architecture_boundary_report.read_text(encoding="utf-8"))
dependency_boundary = json.loads(dependency_boundary_report.read_text(encoding="utf-8"))
ownership_map = json.loads(ownership_map_report.read_text(encoding="utf-8"))
pointer_integrity = json.loads(pointer_integrity_report.read_text(encoding="utf-8"))

payload = {
    "schema_version": "1.0",
    "generated_utc": generated_utc,
    "repo": {
        "branch": branch,
        "head_sha": head_sha,
    },
    "settings": {
        "strict_capabilities": strict_capabilities,
        "max_unmapped": max_unmapped,
        "fail_on_duplicates": fail_on_duplicates,
        "strict_paths": strict_paths,
        "enforce_ratchet": enforce_ratchet,
        "ratchet_wave_id": ratchet_wave_id or None,
        "enforce_single_writer": enforce_single_writer,
        "single_writer_capabilities": single_writer_capabilities,
        "lifecycle_change_guard": lifecycle_change_guard,
        "architecture_boundary_check": architecture_boundary_check,
        "dependency_boundary_check": dependency_boundary_check,
        "merlin_port_lane_check": merlin_port_lane_check,
        "merlin_scheduler_health_check": merlin_scheduler_health_check,
        "runtime_blocked_gate_check": runtime_blocked_gate_check,
        "enforce_runtime_blocked": enforce_runtime_blocked,
        "enforce_dependency_boundary": enforce_dependency_boundary,
        "ownership_map_check": ownership_map_check,
        "pointer_integrity_check": pointer_integrity_check,
        "enforce_ownership_map": enforce_ownership_map,
        "enforce_pointer_integrity": enforce_pointer_integrity,
    },
    "checks": {
        "component_registry": bool(component.get("ok")),
        "capability_naming": bool(capability.get("ok")),
        "next_agent_prompt": bool(next_agent.get("ok")),
        "step_back_playbooks": bool(step_back_playbook.get("ok")),
        "host_control_policy_packs": bool(host_policy_pack.get("ok")),
        "salvage_manifests": bool(salvage_manifest.get("ok")),
        "library_consumption_contract": bool(library_consumption.get("ok")),
        "merlin_port_lane_policy": bool(merlin_port_lane.get("ok")),
        "merlin_scheduler_health": bool(merlin_scheduler_health.get("ok")),
        "runtime_blocked_gate": bool(runtime_blocked_gate.get("ok")),
        "capability_ratchet": bool(ratchet.get("ok")),
        "single_writer_capability": bool(single_writer.get("ok")),
        "lifecycle_change_guard": bool(lifecycle_change.get("ok")),
        "architecture_boundary": bool(architecture_boundary.get("ok")),
        "dependency_boundary": bool(dependency_boundary.get("ok", True)),
        "ownership_map": bool(ownership_map.get("ok")),
        "pointer_integrity": bool(pointer_integrity.get("ok")),
    },
    "component_registry": {
        "components": component.get("components"),
        "warnings": len(component.get("warnings") or []),
        "errors": len(component.get("errors") or []),
        "report": str(component_report),
    },
    "capability_naming": {
        "total_capabilities": capability.get("total_capabilities"),
        "canonical_capabilities": capability.get("canonical_capabilities"),
        "non_canonical_capabilities": capability.get("non_canonical_capabilities"),
        "unmapped_non_canonical": capability.get("unmapped_non_canonical"),
        "duplicate_capability_count": capability.get("duplicate_capability_count"),
        "fail_reasons": capability.get("fail_reasons", []),
        "report": str(capability_report),
    },
    "next_agent_prompt": {
        "files_scanned": next_agent.get("files_scanned"),
        "warnings": len(next_agent.get("warnings") or []),
        "errors": len(next_agent.get("errors") or []),
        "report": str(next_agent_report),
    },
    "step_back_playbooks": {
        "required_playbooks": step_back_playbook.get("requiredPlaybooks"),
        "warnings": len(step_back_playbook.get("warnings") or []),
        "errors": len(step_back_playbook.get("errors") or []),
        "report": str(step_back_playbook_report),
    },
    "host_control_policy_packs": {
        "policy_pack_count": host_policy_pack.get("policyPackCount"),
        "warnings": len(host_policy_pack.get("warnings") or []),
        "errors": len(host_policy_pack.get("errors") or []),
        "report": str(host_policy_pack_report),
    },
    "salvage_manifests": {
        "manifest_count": salvage_manifest.get("manifestCount"),
        "warnings": len(salvage_manifest.get("warnings") or []),
        "errors": len(salvage_manifest.get("errors") or []),
        "report": str(salvage_manifest_report),
    },
    "library_consumption_contract": {
        "external_dependencies": len(library_consumption.get("externalDependencies") or []),
        "warnings": len(library_consumption.get("warnings") or []),
        "errors": len(library_consumption.get("errors") or []),
        "report": str(library_consumption_report),
    },
    "merlin_port_lane_policy": {
        "warnings": len(merlin_port_lane.get("warnings") or []),
        "errors": len(merlin_port_lane.get("errors") or []),
        "report": str(merlin_port_lane_report),
    },
    "merlin_scheduler_health": {
        "status": merlin_scheduler_health.get("status"),
        "ok": bool(merlin_scheduler_health.get("ok")),
        "reasons": merlin_scheduler_health.get("reasons", []),
        "report": str(merlin_scheduler_health_report),
    },
    "runtime_blocked_gate": {
        "ok": bool(runtime_blocked_gate.get("ok")),
        "enforced": bool(runtime_blocked_gate.get("enforced")),
        "runtime_blocked_component_count": runtime_blocked_gate.get("runtime_blocked_component_count"),
        "runtime_blocked_components": runtime_blocked_gate.get("runtime_blocked_components", []),
        "warnings": runtime_blocked_gate.get("warnings", []),
        "reasons": runtime_blocked_gate.get("reasons", []),
        "report": str(runtime_blocked_gate_report),
    },
    "capability_ratchet": {
        "wave_id": (ratchet.get("wave") or {}).get("waveId"),
        "ok": bool(ratchet.get("ok")),
        "fail_reasons": ratchet.get("failReasons", []),
        "report": str(ratchet_report),
    },
    "single_writer_capability": {
        "ok": bool(single_writer.get("ok")),
        "capability_count": single_writer.get("capabilityCount"),
        "fail_reasons": single_writer.get("failReasons", []),
        "report": str(single_writer_report),
    },
    "lifecycle_change_guard": {
        "ok": bool(lifecycle_change.get("ok")),
        "checked": lifecycle_change.get("checked"),
        "warnings": lifecycle_change.get("warnings", []),
        "violations": lifecycle_change.get("violations", []),
        "report": str(lifecycle_change_report),
    },
    "architecture_boundary": {
        "ok": bool(architecture_boundary.get("ok")),
        "violation_count": architecture_boundary.get("violationCount"),
        "new_violation_count": architecture_boundary.get("newViolationCount"),
        "report": str(architecture_boundary_report),
    },
    "dependency_boundary": {
        "ok": bool(dependency_boundary.get("ok", True)),
        "violation_count": dependency_boundary.get("violation_count"),
        "new_violation_count": (dependency_boundary.get("baseline") or {}).get("new_violation_count"),
        "resolved_violation_count": (dependency_boundary.get("baseline") or {}).get("resolved_violation_count"),
        "report": str(dependency_boundary_report),
    },
    "ownership_map": {
        "ok": bool(ownership_map.get("ok")),
        "warnings": len(ownership_map.get("warnings") or []),
        "errors": len(ownership_map.get("errors") or []),
        "report": str(ownership_map_report),
    },
    "pointer_integrity": {
        "ok": bool(pointer_integrity.get("ok")),
        "warnings": len(pointer_integrity.get("warnings") or []),
        "errors": len(pointer_integrity.get("errors") or []),
        "report": str(pointer_integrity_report),
    },
}

emit_json_path.parent.mkdir(parents=True, exist_ok=True)
emit_json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(f"wrote governance status JSON: {emit_json_path}")
PY
fi

if [[ "$capability_exit" -ne 0 ]]; then
  exit "$capability_exit"
fi

if [[ "$next_agent_exit" -ne 0 ]]; then
  exit "$next_agent_exit"
fi

if [[ "$enforce_ratchet" -eq 1 && "$ratchet_exit" -ne 0 ]]; then
  exit "$ratchet_exit"
fi

if [[ "$merlin_port_lane_exit" -ne 0 ]]; then
  exit "$merlin_port_lane_exit"
fi

if [[ "$enforce_runtime_blocked" -eq 1 && "$runtime_blocked_gate_exit" -ne 0 ]]; then
  exit "$runtime_blocked_gate_exit"
fi

if [[ "$single_writer_exit" -ne 0 ]]; then
  exit "$single_writer_exit"
fi

if [[ "$lifecycle_change_exit" -ne 0 ]]; then
  exit "$lifecycle_change_exit"
fi

if [[ "$architecture_boundary_exit" -ne 0 ]]; then
  exit "$architecture_boundary_exit"
fi

if [[ "$enforce_dependency_boundary" -eq 1 && "$dependency_boundary_exit" -ne 0 ]]; then
  exit "$dependency_boundary_exit"
fi

if [[ "$enforce_ownership_map" -eq 1 && "$ownership_map_exit" -ne 0 ]]; then
  exit "$ownership_map_exit"
fi

if [[ "$enforce_pointer_integrity" -eq 1 && "$pointer_integrity_exit" -ne 0 ]]; then
  exit "$pointer_integrity_exit"
fi

echo "all governance guardrails passed"
