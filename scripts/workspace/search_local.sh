#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
REPOS_FILE="${REPO_ROOT}/config/workspace/repos.txt"

query=""
threads=1
max_file_size="1M"
all_repos=0
max_repos=1
repo_selectors=()

usage() {
  cat <<'EOF'
Usage: bash scripts/workspace/search_local.sh -Query "<text>" [options]

Options:
  -Query <text>          Required search query.
  -Threads <n>           ripgrep threads (default: 1).
  -MaxFileSize <size>    ripgrep max file size (default: 1M).
  -AllRepos              Search all repos in config/workspace/repos.txt.
  -Repo <name-or-path>   Search selected repo(s) only; repeatable.
  -MaxRepos <n>          In safe mode, limit repo count (default: 1).
  -h | --help            Show help.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -Query|--query)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      query="$2"
      shift 2
      ;;
    -Threads|--threads)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      threads="$2"
      shift 2
      ;;
    -MaxFileSize|--max-file-size)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      max_file_size="$2"
      shift 2
      ;;
    -AllRepos|--all-repos)
      all_repos=1
      shift
      ;;
    -Repo|--repo)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      repo_selectors+=("$2")
      shift 2
      ;;
    -MaxRepos|--max-repos)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      max_repos="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -z "${query}" ]]; then
  echo "error: -Query is required" >&2
  usage >&2
  exit 2
fi

if [[ ! -f "${REPOS_FILE}" ]]; then
  echo "error: missing repos registry: ${REPOS_FILE}" >&2
  exit 1
fi

mapfile -t registered_repos < <(awk 'NF && $1 !~ /^#/ {print $0}' "${REPOS_FILE}")
if [[ ${#registered_repos[@]} -eq 0 ]]; then
  echo "error: repos registry is empty: ${REPOS_FILE}" >&2
  exit 1
fi

select_targets=()

if [[ ${#repo_selectors[@]} -gt 0 ]]; then
  for selector in "${repo_selectors[@]}"; do
    [[ -n "${selector}" ]] || continue
    found=0
    selector_lower="$(printf '%s' "${selector}" | tr '[:upper:]' '[:lower:]')"
    for candidate in "${registered_repos[@]}"; do
      leaf="$(basename "${candidate}")"
      candidate_lower="$(printf '%s' "${candidate}" | tr '[:upper:]' '[:lower:]')"
      leaf_lower="$(printf '%s' "${leaf}" | tr '[:upper:]' '[:lower:]')"
      if [[ "${candidate_lower}" == "${selector_lower}" || "${leaf_lower}" == "${selector_lower}" ]]; then
        select_targets+=("${candidate}")
        found=1
      fi
    done

    if [[ ${found} -eq 0 ]]; then
      explicit="${selector}"
      if [[ ! -d "${explicit}" ]]; then
        explicit="${REPO_ROOT}/${selector}"
      fi
      if [[ -d "${explicit}" && -e "${explicit}/.git" ]]; then
        select_targets+=("${explicit}")
        echo "[scope] using explicit repo path outside registry: ${explicit}"
      else
        echo "[warn] repo selector not found in registry or local repo paths: ${selector}"
      fi
    fi
  done
elif [[ ${all_repos} -eq 1 ]]; then
  select_targets=("${registered_repos[@]}")
else
  total="${#registered_repos[@]}"
  limit="${max_repos}"
  if [[ "${limit}" -lt 1 ]]; then
    limit=1
  fi
  if [[ "${limit}" -lt "${total}" ]]; then
    echo "[scope] safe mode scanning ${limit}/${total} repo(s). Use -AllRepos for cross-repo scan."
  fi
  for ((i=0; i<limit && i<total; i++)); do
    select_targets+=("${registered_repos[$i]}")
  done
fi

if [[ ${#select_targets[@]} -eq 0 ]]; then
  echo "error: no target repos resolved" >&2
  exit 1
fi

rg_bin=""
if command -v rg >/dev/null 2>&1; then
  rg_bin="$(command -v rg)"
fi

for repo in "${select_targets[@]}"; do
  [[ -d "${repo}" ]] || continue
  echo "[rg] ${repo}"

  if [[ -n "${rg_bin}" ]]; then
    set +e
    "${rg_bin}" \
      --line-number \
      --hidden \
      --no-heading \
      --glob '!**/.git/**' \
      --threads "${threads}" \
      --max-filesize "${max_file_size}" \
      -- "${query}" "${repo}"
    rc=$?
    set -e
    if [[ ${rc} -gt 1 ]]; then
      echo "[warn] rg failed in ${repo} (exit=${rc})"
    fi
    continue
  fi

  if [[ -e "${repo}/.git" ]]; then
    set +e
    git -C "${repo}" grep -n -- "${query}"
    rc=$?
    set -e
    if [[ ${rc} -gt 1 ]]; then
      echo "[warn] git grep failed in ${repo} (exit=${rc})"
    fi
  else
    echo "[warn] skipping non-git repo path: ${repo}"
  fi
done
