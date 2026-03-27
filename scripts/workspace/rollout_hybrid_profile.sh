#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

install_scheduler=0
start_time="02:15"
skip_index_build=0
discover_siblings=0
include_submodules=0
propagate_ignore_blocks=0
skip_scope_validation=0
python_exe=""
dry_run=0
repos_file=""
repo_selectors=()

usage() {
  cat <<'EOF'
Usage: bash scripts/workspace/rollout_hybrid_profile.sh [options]

Options:
  -InstallScheduler            Install nightly index scheduler (Windows/PowerShell lane)
  -StartTime <HH:mm>           Scheduler start time (default: 02:15)
  -SkipIndexBuild              Skip index build step
  -DiscoverSiblings            Include sibling repos in profile generation
  -IncludeSubmodules           Include submodule repos in profile generation
  -Repo <name-or-path>         Explicit repo include (repeatable)
  -ReposFile <path>            Input repo list for profile apply
  -PropagateIgnoreBlocks       Push managed ignore blocks to all selected repos
  -SkipScopeValidation         Skip validate_repo_scope.py
  -PythonExe <path>            Preferred Python executable
  -DryRun                      Run apply profile in dry-run mode and skip side effects
  -h | --help                  Show help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -InstallScheduler|--install-scheduler)
      install_scheduler=1
      shift
      ;;
    -StartTime|--start-time)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      start_time="$2"
      shift 2
      ;;
    -SkipIndexBuild|--skip-index-build)
      skip_index_build=1
      shift
      ;;
    -DiscoverSiblings|--discover-siblings)
      discover_siblings=1
      shift
      ;;
    -IncludeSubmodules|--include-submodules)
      include_submodules=1
      shift
      ;;
    -Repo|--repo)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      repo_selectors+=("$2")
      shift 2
      ;;
    -ReposFile|--repos-file)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      repos_file="$2"
      shift 2
      ;;
    -PropagateIgnoreBlocks|--propagate-ignore-blocks)
      propagate_ignore_blocks=1
      shift
      ;;
    -SkipScopeValidation|--skip-scope-validation)
      skip_scope_validation=1
      shift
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

apply_script="${REPO_ROOT}/scripts/workspace/apply_hybrid_repo_profile.py"
scope_validator="${REPO_ROOT}/scripts/workspace/validate_repo_scope.py"

echo "[1/3] Applying workspace scope profile"
apply_args=("${apply_script}")
[[ ${discover_siblings} -eq 1 ]] && apply_args+=("--discover-siblings")
[[ ${include_submodules} -eq 1 ]] && apply_args+=("--include-submodules")
[[ ${propagate_ignore_blocks} -eq 1 ]] && apply_args+=("--propagate-ignore-blocks")
[[ ${dry_run} -eq 1 ]] && apply_args+=("--dry-run")
if [[ -n "${repos_file}" ]]; then
  apply_args+=("--repos-file" "${repos_file}")
fi
if [[ ${#repo_selectors[@]} -gt 0 ]]; then
  for repo in "${repo_selectors[@]}"; do
    apply_args+=("--repo" "${repo}")
  done
fi
"${python_bin}" "${apply_args[@]}"

if [[ ${skip_scope_validation} -eq 0 && -f "${scope_validator}" ]]; then
  echo "[scope] Validating repo registry scope"
  scope_report="${REPO_ROOT}/artifacts/diagnostics/repo_scope_validation.json"
  scope_args=(
    "${scope_validator}"
    "--repo-root" "${REPO_ROOT}"
    "--require-primary"
    "--json-out" "${scope_report}"
  )
  if [[ ${discover_siblings} -eq 1 || ${include_submodules} -eq 1 || ${#repo_selectors[@]} -gt 0 || -n "${repos_file}" ]]; then
    scope_args+=("--max-repos" "250" "--allow-any")
  else
    scope_args+=("--max-repos" "1")
  fi
  "${python_bin}" "${scope_args[@]}"
  echo "[scope] Validation report: ${scope_report}"
elif [[ ${skip_scope_validation} -eq 1 ]]; then
  echo "[scope] Scope validation skipped by flag"
fi

if [[ ${skip_index_build} -eq 0 ]]; then
  echo "[2/3] Building search index"
  index_args=()
  if [[ -n "${python_exe}" ]]; then
    index_args+=("-PythonExe" "${python_exe}")
  fi
  [[ ${dry_run} -eq 1 ]] && index_args+=("-DryRun")
  bash "${SCRIPT_DIR}/index_build.sh" "${index_args[@]}"
else
  echo "[2/3] Skipped index build"
fi

if [[ ${install_scheduler} -eq 1 ]]; then
  echo "[3/3] Installing nightly scheduler"
  scheduler_ps1="${SCRIPT_DIR}/install_index_scheduler.ps1"
  if command -v powershell.exe >/dev/null 2>&1; then
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "${scheduler_ps1}")" -StartTime "${start_time}"
  elif [[ ${dry_run} -eq 1 ]]; then
    echo "[dry-run] scheduler install requested but PowerShell is unavailable in this shell."
  else
    echo "error: scheduler install requires PowerShell (install_index_scheduler.ps1)." >&2
    exit 1
  fi
else
  echo "[3/3] Scheduler unchanged (use -InstallScheduler to enable)"
fi

echo "Hybrid rollout complete."
