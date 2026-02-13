#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage:
  scripts/print_subrepo_snapshot.sh [--output <path>]

Print a markdown snapshot of key sub-repo entry points and pinned submodule SHAs.
USAGE
}

output_path=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    -o|--output)
      if [[ $# -lt 2 ]]; then
        echo "error: --output requires a path" >&2
        exit 1
      fi
      output_path="$2"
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

declare -a repos=(
  "AndroidApp"
  "Library"
  "Maelstrom"
  "Merlin"
  "MyFortress"
  "Workbench"
)

declare -A entry_points
entry_points[AndroidApp]='`README.md`, `docs/README.md`, `docs/README_INDEX_POINTER.md`, `docs/GATE_GOVERNANCE_POINTER.md`'
entry_points[Library]='`README.md`, `INDEX.md`, `docs/README.md`, `docs/GATE_GOVERNANCE_POINTER.md`'
entry_points[Maelstrom]='`docs/repo-alignment/README.md`'
entry_points[Merlin]='`README.md`, `docs/protocols/README.md`, `docs/GATE_GOVERNANCE_POINTER.md`'
entry_points[MyFortress]='`README.md`, `docs/README.md`, `docs/GATE_GOVERNANCE_POINTER.md`'
entry_points[Workbench]='`README.md`, `docs/README.md`, `docs/GATE_GOVERNANCE_POINTER.md`'

snapshot_ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

emit() {
  echo "## Sub-Repo Entry Map (Snapshot: ${snapshot_ts})"
  echo "| Repo | Local Governance/Index Entry | Pinned Submodule SHA |"
  echo "|---|---|---|"

  local repo tree_line sha
  for repo in "${repos[@]}"; do
    tree_line="$(git ls-tree HEAD "$repo" || true)"
    sha=""
    if [[ -n "$tree_line" ]]; then
      sha="$(awk '{print $3}' <<<"$tree_line")"
    fi
    if [[ -z "$sha" ]]; then
      sha="(missing)"
    fi
    echo "| \`$repo\` | ${entry_points[$repo]} | \`$sha\` |"
  done

  echo
  echo 'Refresh command:'
  echo '```bash'
  echo 'git ls-tree HEAD AndroidApp Library Maelstrom Merlin MyFortress Workbench'
  echo '```'
}

if [[ -n "$output_path" ]]; then
  emit > "$output_path"
  echo "wrote snapshot to $output_path"
else
  emit
fi
