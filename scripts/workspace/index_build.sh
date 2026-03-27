#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

index_dir="${REPO_ROOT}/artifacts/search-index"
sqlite_max_file_size=500000
python_exe=""
dry_run=0

usage() {
  cat <<'EOF'
Usage: bash scripts/workspace/index_build.sh [options]

Options:
  -IndexDir <path>           Index output directory (default: artifacts/search-index)
  -SqliteMaxFileSize <bytes> Max indexed file size for sqlite build (default: 500000)
  -PythonExe <path>          Preferred Python executable
  -DryRun                    Print plan only
  -h | --help                Show help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -IndexDir|--index-dir)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      index_dir="$2"
      shift 2
      ;;
    -SqliteMaxFileSize|--sqlite-max-file-size)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      sqlite_max_file_size="$2"
      shift 2
      ;;
    -PythonExe|--python-exe)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      python_exe="$2"
      shift 2
      ;;
    -DryRun|--dry-run)
      dry_run=1
      shift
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

if ! python_bin="$(resolve_python)"; then
  echo "error: No Python runtime found. Install Python or pass -PythonExe." >&2
  exit 1
fi

repos_file="${REPO_ROOT}/config/workspace/repos.txt"
sqlite_builder="${REPO_ROOT}/scripts/workspace/build_sqlite_index.py"
apply_profile_script="${REPO_ROOT}/scripts/workspace/apply_hybrid_repo_profile.py"
sqlite_db="${index_dir}/aas_index.db"

if [[ ${dry_run} -eq 1 ]]; then
  echo "Dry-run: index build plan"
  echo "  RepoRoot: ${REPO_ROOT}"
  echo "  Python: ${python_bin}"
  echo "  IndexDir: ${index_dir}"
  echo "  SqliteMaxFileSize: ${sqlite_max_file_size}"
  if command -v zoekt-index >/dev/null 2>&1; then
    echo "  Backend: zoekt-index"
  else
    echo "  Backend: sqlite"
  fi
  exit 0
fi

if [[ ! -f "${repos_file}" ]]; then
  echo "[info] repos registry missing; generating workspace profile..."
  "${python_bin}" "${apply_profile_script}"
fi

if command -v zoekt-index >/dev/null 2>&1; then
  mkdir -p "${index_dir}"
  while IFS= read -r repo; do
    [[ -n "${repo}" ]] || continue
    [[ "${repo}" =~ ^[[:space:]]*# ]] && continue
    if [[ -d "${repo}" ]]; then
      echo "[index] ${repo}"
      zoekt-index -index "${index_dir}" "${repo}"
    fi
  done <"${repos_file}"
  echo "Index build complete: ${index_dir}"
  exit 0
fi

echo "[info] zoekt-index unavailable; building sqlite index instead"
mkdir -p "${index_dir}"
rm -f "${sqlite_db}" "${sqlite_db}-wal" "${sqlite_db}-shm"
"${python_bin}" "${sqlite_builder}" \
  --repos-file "${repos_file}" \
  --index-file "${sqlite_db}" \
  --max-file-size "${sqlite_max_file_size}"
echo "Index build complete: ${sqlite_db}"
