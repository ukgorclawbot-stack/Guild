#!/usr/bin/env bash
set -euo pipefail

handoff_file=".aas/alignment/HANDOFF_NEXT_AGENT_2026-02-13.md"

usage() {
  cat <<'USAGE'
Usage:
  scripts/check_subrepo_snapshot_sync.sh [--handoff <path>]

Validates that the sub-repo entry map table in the handoff doc matches
current output from scripts/print_subrepo_snapshot.sh.
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --handoff)
      if [[ $# -lt 2 ]]; then
        echo "error: --handoff requires a path" >&2
        exit 1
      fi
      handoff_file="$2"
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

if [[ ! -f "$handoff_file" ]]; then
  echo "error: handoff file not found: $handoff_file" >&2
  exit 1
fi

tmp_expected_raw="$(mktemp)"
tmp_expected_table="$(mktemp)"
tmp_actual_table="$(mktemp)"
trap 'rm -f "$tmp_expected_raw" "$tmp_expected_table" "$tmp_actual_table"' EXIT

./scripts/print_subrepo_snapshot.sh > "$tmp_expected_raw"

awk '
  /^\| Repo \|/ {in_table=1}
  in_table && /^\|/ {print; next}
  in_table && !/^\|/ {exit}
' "$tmp_expected_raw" > "$tmp_expected_table"

awk '
  $0 == "## Sub-Repo Entry Map Snapshot" {in_section=1; next}
  in_section && /^## / {exit}
  in_section && /^\| Repo \|/ {in_table=1}
  in_table && /^\|/ {print; next}
  in_table && !/^\|/ {exit}
' "$handoff_file" > "$tmp_actual_table"

if [[ ! -s "$tmp_actual_table" ]]; then
  echo "error: no sub-repo table found in $handoff_file" >&2
  exit 1
fi

if ! diff -u "$tmp_expected_table" "$tmp_actual_table"; then
  echo
  echo "snapshot table drift detected in $handoff_file" >&2
  echo "expected table source: scripts/print_subrepo_snapshot.sh" >&2
  echo "refresh command: ./scripts/print_subrepo_snapshot.sh" >&2
  exit 1
fi

echo "sub-repo snapshot table is in sync: $handoff_file"
