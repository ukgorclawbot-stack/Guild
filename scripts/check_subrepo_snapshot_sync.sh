#!/usr/bin/env bash
set -euo pipefail

handoff_file=".aas/alignment/HANDOFF_NEXT_AGENT_2026-02-13.md"
alignment_file="docs/AAS_CONTROL_PLANE_ALIGNMENT.md"
fix_mode=0

usage() {
  cat <<'USAGE'
Usage:
  scripts/check_subrepo_snapshot_sync.sh [--handoff <path>] [--alignment <path>] [--fix]

Validates that sub-repo entry map tables in handoff/alignment docs match
current output from scripts/print_subrepo_snapshot.sh.

Options:
  --fix   Rewrite target tables to match scripts/print_subrepo_snapshot.sh output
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
    --alignment)
      if [[ $# -lt 2 ]]; then
        echo "error: --alignment requires a path" >&2
        exit 1
      fi
      alignment_file="$2"
      shift 2
      ;;
    --fix)
      fix_mode=1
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

tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

tmp_expected_raw="$tmp_dir/expected_raw.md"
tmp_expected_table="$tmp_dir/expected_table.md"

bash scripts/print_subrepo_snapshot.sh > "$tmp_expected_raw"

awk '
  /^\| Repo \|/ {in_table=1}
  in_table && /^\|/ {print; next}
  in_table && !/^\|/ {exit}
' "$tmp_expected_raw" > "$tmp_expected_table"

extract_doc_table() {
  local file="$1"
  local section_re="$2"
  local out="$3"
  awk -v section_re="$section_re" '
    $0 ~ section_re {in_section=1; next}
    in_section && /^## / {exit}
    in_section && /^\| Repo \|/ {in_table=1}
    in_table && /^\|/ {print; next}
    in_table && !/^\|/ {exit}
  ' "$file" > "$out"
}

rewrite_doc_table() {
  local file="$1"
  local section_re="$2"
  local out="$tmp_dir/rewrite_$(basename "$file").md"
  local status=0

  awk -v section_re="$section_re" -v table_file="$tmp_expected_table" '
    function emit_expected_table(ln) {
      while ((getline ln < table_file) > 0) {
        print ln
      }
      close(table_file)
    }
    {
      if ($0 ~ section_re) {
        in_section=1
        print
        next
      }

      if (in_section && !replaced && /^\| Repo \|/) {
        emit_expected_table()
        replaced=1
        skipping_old=1
        next
      }

      if (skipping_old && /^\|/) {
        next
      }
      if (skipping_old && !/^\|/) {
        skipping_old=0
      }

      if (in_section && /^## /) {
        in_section=0
      }

      print
    }
    END {
      if (!replaced) {
        exit 2
      }
    }
  ' "$file" > "$out" || status=$?

  if [[ "$status" -eq 2 ]]; then
    echo "error: failed to locate table block to rewrite in $file" >&2
    return 1
  fi
  if [[ "$status" -ne 0 ]]; then
    echo "error: failed to rewrite table in $file" >&2
    return 1
  fi

  mv "$out" "$file"
  echo "rewrote sub-repo snapshot table in $file"
}

check_target() {
  local file="$1"
  local section_re="$2"
  local name="$3"
  local actual="$tmp_dir/actual_${name}.md"

  if [[ ! -f "$file" ]]; then
    echo "error: target file not found: $file" >&2
    return 1
  fi

  extract_doc_table "$file" "$section_re" "$actual"
  if [[ ! -s "$actual" ]]; then
    echo "error: no sub-repo table found in $file" >&2
    return 1
  fi

  if ! diff -u "$tmp_expected_table" "$actual"; then
    echo
    echo "snapshot table drift detected in $file" >&2
    echo "expected table source: scripts/print_subrepo_snapshot.sh" >&2
    echo "refresh command: bash scripts/print_subrepo_snapshot.sh" >&2
    return 1
  fi

  echo "sub-repo snapshot table is in sync: $file"
  return 0
}

has_error=0
check_target "$handoff_file" '^## Sub-Repo Entry Map Snapshot$' "handoff" || has_error=1
check_target "$alignment_file" '^## Sub-Repo Entry Map [(]Snapshot:' "alignment" || has_error=1

if [[ "$has_error" -ne 0 ]]; then
  if [[ "$fix_mode" -eq 1 ]]; then
    rewrite_doc_table "$handoff_file" '^## Sub-Repo Entry Map Snapshot$' || exit 1
    rewrite_doc_table "$alignment_file" '^## Sub-Repo Entry Map [(]Snapshot:' || exit 1

    check_target "$handoff_file" '^## Sub-Repo Entry Map Snapshot$' "handoff" || exit 1
    check_target "$alignment_file" '^## Sub-Repo Entry Map [(]Snapshot:' "alignment" || exit 1
    exit 0
  fi

  exit 1
fi
