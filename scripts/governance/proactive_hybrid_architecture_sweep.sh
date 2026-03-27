#!/usr/bin/env bash
set -euo pipefail

# Proactive governance sweep for hybrid architecture drift.

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$repo_root" ]]; then
  echo "error: run inside a git repository" >&2
  exit 1
fi

cd "$repo_root"

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 is required" >&2
  exit 1
fi

echo "[1/3] governance guardrails"
bash scripts/check_governance_guardrails.sh --enforce-single-writer --single-writer-capability game.command --emit-json artifacts/diagnostics/governance_guardrails_status.json

echo "[2/3] lifecycle posture"
python3 scripts/governance/evaluate_component_lifecycle.py

echo "[3/4] alias retirement readiness"
python3 scripts/governance/evaluate_alias_retirement_readiness.py

echo "[4/4] cp4a collector"
python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py

echo "proactive hybrid architecture sweep complete"
echo "- artifacts/diagnostics/governance_guardrails_status.json"
echo "- artifacts/diagnostics/component_lifecycle_posture.json"
echo "- artifacts/diagnostics/capability_alias_retirement_status.json"
echo "- artifacts/diagnostics/composition_maelstrom_cp4a_collector_status.json"
