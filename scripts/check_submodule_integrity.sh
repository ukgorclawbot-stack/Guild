#!/usr/bin/env bash
set -euo pipefail

allow_relative_url=0

usage() {
  cat <<'USAGE'
Usage:
  scripts/check_submodule_integrity.sh [--allow-relative-url]

Checks:
1. every submodule in .gitmodules has a path and URL
2. each path is tracked in HEAD as a gitlink (mode 160000)
3. gitlink SHA and `git submodule status --cached` SHA are consistent
4. submodule URLs are canonical GitHub URLs (or relative if explicitly allowed)
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --allow-relative-url)
      allow_relative_url=1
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

if [[ ! -f ".gitmodules" ]]; then
  echo "ok: no .gitmodules file found"
  exit 0
fi

mapfile -t names < <(
  git config -f .gitmodules --name-only --get-regexp '^submodule\..*\.path$' \
    | sed -E 's/^submodule\.([^.]*)\.path$/\1/' \
    | sort
)

if [[ ${#names[@]} -eq 0 ]]; then
  echo "ok: .gitmodules contains no submodule entries"
  exit 0
fi

declare -A seen_paths=()
failures=0

echo "checking ${#names[@]} submodule entries..."
for name in "${names[@]}"; do
  path="$(git config -f .gitmodules --get "submodule.${name}.path" || true)"
  url="$(git config -f .gitmodules --get "submodule.${name}.url" || true)"

  if [[ -z "$path" ]]; then
    echo "fail: submodule.${name}.path is missing" >&2
    failures=$((failures + 1))
    continue
  fi
  if [[ -z "$url" ]]; then
    echo "fail: submodule.${name}.url is missing (path=$path)" >&2
    failures=$((failures + 1))
  fi

  if [[ -n "${seen_paths[$path]+x}" ]]; then
    echo "fail: duplicate submodule path '$path' for '${name}' and '${seen_paths[$path]}'" >&2
    failures=$((failures + 1))
  else
    seen_paths["$path"]="$name"
  fi

  tree_line="$(git ls-tree HEAD "$path" || true)"
  mode="$(awk '{print $1}' <<<"$tree_line")"
  sha="$(awk '{print $3}' <<<"$tree_line")"

  if [[ -z "$tree_line" ]]; then
    echo "fail: submodule path '$path' not present in HEAD tree" >&2
    failures=$((failures + 1))
  else
    if [[ "$mode" != "160000" ]]; then
      echo "fail: path '$path' is not a gitlink in HEAD (mode=$mode)" >&2
      failures=$((failures + 1))
    fi
    if [[ ! "$sha" =~ ^[0-9a-f]{40}$ ]]; then
      echo "fail: path '$path' has invalid gitlink SHA '$sha'" >&2
      failures=$((failures + 1))
    fi
  fi

  cached_line="$(git submodule status --cached -- "$path" 2>/dev/null | head -n1 || true)"
  cached_sha="$(awk '{gsub(/^[-+U ]/,"",$1); print $1}' <<<"$cached_line")"
  if [[ -n "$cached_sha" && -n "$sha" && "$cached_sha" != "$sha" ]]; then
    echo "fail: SHA mismatch for '$path' (ls-tree=$sha, submodule-status=$cached_sha)" >&2
    failures=$((failures + 1))
  fi

  if [[ -n "$url" ]]; then
    if [[ "$url" =~ ^https://github\.com/[^/]+/[^/]+\.git$ ]]; then
      :
    elif [[ "$url" =~ ^git@github\.com:[^/]+/[^/]+\.git$ ]]; then
      :
    elif [[ "$allow_relative_url" -eq 1 && "$url" =~ ^\.\./[^/]+$ ]]; then
      :
    else
      echo "fail: non-canonical submodule URL for '$path': $url" >&2
      failures=$((failures + 1))
    fi
  fi

  short_sha="${sha:0:8}"
  echo "ok: ${name} path=${path} sha=${short_sha} url=${url}"
done

if [[ "$failures" -ne 0 ]]; then
  echo "submodule integrity check failed with $failures issue(s)" >&2
  exit 1
fi

echo "submodule integrity check passed"
