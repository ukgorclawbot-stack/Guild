#!/usr/bin/env bash
set -euo pipefail

apply=0
backup_root="_tmp"
submodule_path="guild"

usage() {
  cat <<'USAGE'
Usage:
  scripts/workspace/rollback_guild_submodule.sh [--apply] [--backup-root <path>]

Default mode is dry-run. In --apply mode this script:
1. exports current guild/ submodule working tree content (excluding .git)
2. removes the guild gitlink from the index
3. removes the guild entry from .gitmodules
4. materializes guild/ as a normal directory with exported content
5. stages rollback changes for commit

Options:
  --apply                 Execute rollback changes (default is dry-run)
  --backup-root <path>    Backup root relative to repo root (default: _tmp)
  -h, --help              Show help
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --apply)
      apply=1
      shift
      ;;
    --backup-root)
      if [[ $# -lt 2 ]]; then
        echo "error: --backup-root requires a path" >&2
        exit 1
      fi
      backup_root="$2"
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

if [[ ! -f ".gitmodules" ]]; then
  echo "error: .gitmodules not found; nothing to roll back" >&2
  exit 1
fi

section_name="$(
  git config -f .gitmodules --get-regexp '^submodule\..*\.path$' \
    | awk -v want_path="$submodule_path" '$2 == want_path {print $1}' \
    | sed -E 's/^submodule\.([^.]*)\.path$/\1/' \
    | head -n1
)"

if [[ -z "$section_name" ]]; then
  echo "error: no .gitmodules entry found for path '$submodule_path'" >&2
  exit 1
fi

submodule_url="$(git config -f .gitmodules --get "submodule.${section_name}.url" || true)"
if [[ -z "$submodule_url" ]]; then
  echo "error: submodule.${section_name}.url is missing" >&2
  exit 1
fi

tree_line="$(git ls-tree HEAD -- "$submodule_path" || true)"
tree_mode="$(awk '{print $1}' <<<"$tree_line")"
tree_sha="$(awk '{print $3}' <<<"$tree_line")"

if [[ -z "$tree_line" ]]; then
  echo "error: path '$submodule_path' is not present in HEAD tree" >&2
  exit 1
fi
if [[ "$tree_mode" != "160000" ]]; then
  echo "error: path '$submodule_path' is not a gitlink in HEAD (mode=$tree_mode)" >&2
  exit 1
fi
if [[ ! -d "$submodule_path" ]]; then
  echo "error: directory '$submodule_path' does not exist in working tree" >&2
  echo "hint: run 'git submodule update --init -- $submodule_path' first" >&2
  exit 1
fi

timestamp="$(date +%Y%m%d_%H%M%S)"
backup_dir="${repo_root}/${backup_root%/}/guild_submodule_rollback_${timestamp}"
export_dir="${backup_dir}/export"
meta_file="${backup_dir}/metadata.txt"

submodule_head="(unavailable)"
if git -C "$submodule_path" rev-parse --verify HEAD >/dev/null 2>&1; then
  submodule_head="$(git -C "$submodule_path" rev-parse HEAD)"
fi

dirty_submodule=0
if git -C "$submodule_path" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if [[ -n "$(git -C "$submodule_path" status --porcelain 2>/dev/null || true)" ]]; then
    dirty_submodule=1
  fi
fi

echo "Guild submodule rollback plan"
echo "  repo root:        $repo_root"
echo "  submodule name:   $section_name"
echo "  submodule path:   $submodule_path"
echo "  submodule url:    $submodule_url"
echo "  HEAD gitlink sha: $tree_sha"
echo "  local guild HEAD: $submodule_head"
echo "  backup dir:       $backup_dir"

if [[ "$dirty_submodule" -eq 1 ]]; then
  echo "warning: guild submodule has local modifications; export will include them"
fi

if [[ "$apply" -ne 1 ]]; then
  echo
  echo "dry-run only. Re-run with --apply to execute."
  exit 0
fi

mkdir -p "$export_dir"

# Export current guild content so the directory can be rehydrated as plain files.
( cd "$submodule_path" && tar --exclude=.git -cf - . ) | ( cd "$export_dir" && tar -xf - )

cat >"$meta_file" <<EOF
timestamp=$timestamp
repo_root=$repo_root
submodule_name=$section_name
submodule_path=$submodule_path
submodule_url=$submodule_url
head_gitlink_sha=$tree_sha
local_submodule_head=$submodule_head
EOF

git rm --cached "$submodule_path"
git config -f .gitmodules --remove-section "submodule.${section_name}"
git config --remove-section "submodule.${section_name}" >/dev/null 2>&1 || true

if ! git config -f .gitmodules --get-regexp '^submodule\..*\.path$' >/dev/null 2>&1; then
  rm -f .gitmodules
fi

rm -rf "$submodule_path"
mkdir -p "$submodule_path"
( cd "$export_dir" && tar -cf - . ) | ( cd "$submodule_path" && tar -xf - )

git add -A -- "$submodule_path"
git add -A -- .gitmodules

echo
echo "Rollback applied and staged."
echo "Backup/export location: $backup_dir"
echo "Staged changes:"
git status --short -- "$submodule_path" .gitmodules
