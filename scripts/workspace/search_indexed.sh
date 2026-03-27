#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

query=""
index_dir="${REPO_ROOT}/artifacts/search-index"
fallback_all_repos=0
python_exe=""

usage() {
  cat <<'EOF'
Usage: bash scripts/workspace/search_indexed.sh -Query "<text>" [options]

Options:
  -Query <text>          Required search query.
  -IndexDir <path>       Index directory (default: artifacts/search-index).
  -FallbackAllRepos      On fallback, scan all repos instead of primary only.
  -PythonExe <path>      Preferred Python executable for sqlite index query.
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
    -IndexDir|--index-dir)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      index_dir="$2"
      shift 2
      ;;
    -FallbackAllRepos|--fallback-all-repos)
      fallback_all_repos=1
      shift
      ;;
    -PythonExe|--python-exe)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      python_exe="$2"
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

resolve_python() {
  local candidate
  local -a candidates=()
  if [[ -n "${python_exe}" ]]; then
    candidates+=("${python_exe}")
  fi
  candidates+=(
    "${REPO_ROOT}/.venv_wsl/bin/python"
    "${REPO_ROOT}/.venv/bin/python"
    "python3"
    "python"
  )

  for candidate in "${candidates[@]}"; do
    if command -v "${candidate}" >/dev/null 2>&1; then
      if "${candidate}" --version >/dev/null 2>&1; then
        printf '%s\n' "${candidate}"
        return 0
      fi
    elif [[ -x "${candidate}" ]]; then
      if "${candidate}" --version >/dev/null 2>&1; then
        printf '%s\n' "${candidate}"
        return 0
      fi
    fi
  done
  return 1
}

if command -v zoekt >/dev/null 2>&1 && compgen -G "${index_dir}/*.zoekt" >/dev/null 2>&1; then
  echo "[zoekt] querying indexed search"
  set +e
  zoekt -index "${index_dir}" "${query}"
  rc=$?
  set -e
  if [[ ${rc} -eq 0 ]]; then
    exit 0
  fi
  echo "[info] zoekt returned no results, using scoped rg"
else
  echo "[info] zoekt index unavailable"
fi

sqlite_db="${index_dir}/aas_index.db"
sqlite_searcher="${REPO_ROOT}/scripts/workspace/search_sqlite_index.py"
if [[ -f "${sqlite_db}" ]]; then
  if python_bin="$(resolve_python)"; then
    echo "[sqlite] querying fallback index"
    set +e
    "${python_bin}" "${sqlite_searcher}" --index-file "${sqlite_db}" --query "${query}"
    rc=$?
    set -e
    if [[ ${rc} -eq 0 ]]; then
      exit 0
    fi
    if [[ ${rc} -eq 2 ]]; then
      echo "[info] sqlite index returned no results, using scoped rg"
    else
      echo "[warn] sqlite index query failed, using scoped rg"
    fi
  else
    echo "[warn] sqlite index exists but no Python runtime is available; using scoped rg fallback"
  fi
fi

if [[ ${fallback_all_repos} -eq 1 ]]; then
  echo "[info] indexed backend unavailable; falling back to local scan across all registered repos"
  bash "${SCRIPT_DIR}/search_local.sh" -Query "${query}" -AllRepos
else
  echo "[info] indexed backend unavailable; falling back to primary repo only (use -FallbackAllRepos for cross-repo scan)"
  bash "${SCRIPT_DIR}/search_local.sh" -Query "${query}"
fi
