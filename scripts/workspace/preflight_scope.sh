#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

max_repo_scope=1
skip_apply_profile=0
discover_siblings=0
include_submodules=0
skip_health=0
fail_on_health_issues=0
propagate_ignore_blocks=0
allow_any=0
strict_exists=0
python_exe=""
repos_file=""
repo_selectors=()
allow_repos=()

usage() {
  cat <<'EOF'
Usage: bash scripts/workspace/preflight_scope.sh [options]

Options:
  -MaxRepoScope <n>           Max repos allowed in scope validation (default: 1)
  -SkipApplyProfile           Skip apply_hybrid_repo_profile.py
  -DiscoverSiblings           Pass --discover-siblings to profile apply
  -IncludeSubmodules          Pass --include-submodules to profile apply
  -Repo <name-or-path>        Repo selector (repeatable)
  -ReposFile <path>           Alternate repos registry file
  -PropagateIgnoreBlocks      Pass --propagate-ignore-blocks to profile apply
  -AllowRepo <name-or-path>   Allow-list entry for validate_repo_scope.py (repeatable)
  -AllowAny                   Pass --allow-any to validate_repo_scope.py
  -StrictExists               Pass --strict-exists to validate_repo_scope.py
  -SkipHealth                 Skip agentic_health summary
  -FailOnHealthIssues         Fail if health output includes NEEDS_ACTION
  -PythonExe <path>           Preferred Python executable
  -h | --help                 Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -MaxRepoScope|--max-repo-scope)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      max_repo_scope="$2"
      shift 2
      ;;
    -SkipApplyProfile|--skip-apply-profile)
      skip_apply_profile=1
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
    -AllowRepo|--allow-repo|--allow)
      [[ $# -ge 2 ]] || { echo "error: missing value for $1" >&2; exit 2; }
      allow_repos+=("$2")
      shift 2
      ;;
    -AllowAny|--allow-any)
      allow_any=1
      shift
      ;;
    -StrictExists|--strict-exists)
      strict_exists=1
      shift
      ;;
    -SkipHealth|--skip-health)
      skip_health=1
      shift
      ;;
    -FailOnHealthIssues|--fail-on-health-issues)
      fail_on_health_issues=1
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

apply_profile_script="${SCRIPT_DIR}/apply_hybrid_repo_profile.py"
validator_script="${SCRIPT_DIR}/validate_repo_scope.py"
scope_report="${REPO_ROOT}/artifacts/diagnostics/repo_scope_validation_preflight.json"
repos_file_path="${REPO_ROOT}/config/workspace/repos.txt"
if [[ -n "${repos_file}" ]]; then
  repos_file_path="${repos_file}"
fi

if [[ ${skip_apply_profile} -eq 0 ]]; then
  echo "[1/3] Applying workspace profile"
  [[ -f "${apply_profile_script}" ]] || { echo "error: missing ${apply_profile_script}" >&2; exit 1; }
  apply_args=("${apply_profile_script}")
  if [[ ${discover_siblings} -eq 1 ]]; then
    apply_args+=("--discover-siblings")
  fi
  if [[ ${include_submodules} -eq 1 ]]; then
    apply_args+=("--include-submodules")
  fi
  if [[ ${#repo_selectors[@]} -gt 0 ]]; then
    for repo in "${repo_selectors[@]}"; do
      apply_args+=("--repo" "${repo}")
    done
  fi
  if [[ -n "${repos_file}" ]]; then
    apply_args+=("--repos-file" "${repos_file}")
  fi
  if [[ ${propagate_ignore_blocks} -eq 1 ]]; then
    apply_args+=("--propagate-ignore-blocks")
  fi
  "${python_bin}" "${apply_args[@]}"
else
  echo "[1/3] Skipped profile apply"
fi

echo "[2/3] Validating repo scope (max_repos=${max_repo_scope})"
scope_args=(
  "${validator_script}"
  "--repo-root" "${REPO_ROOT}"
  "--repos-file" "${repos_file_path}"
  "--require-primary"
  "--max-repos" "${max_repo_scope}"
  "--json-out" "${scope_report}"
)
if [[ ${allow_any} -eq 1 ]]; then
  scope_args+=("--allow-any")
fi
if [[ ${strict_exists} -eq 1 ]]; then
  scope_args+=("--strict-exists")
fi
if [[ ${#allow_repos[@]} -gt 0 ]]; then
  for allow_repo in "${allow_repos[@]}"; do
    scope_args+=("--allow" "${allow_repo}")
  done
fi
"${python_bin}" "${scope_args[@]}"
echo "[scope] Validation report: ${scope_report}"

if [[ ${skip_health} -eq 0 ]]; then
  echo "[3/3] Health summary"
  health_output="$(bash "${REPO_ROOT}/scripts/agentic_health.sh" -Quiet -MaxRepoScope "${max_repo_scope}")"
  if [[ -n "${health_output}" ]]; then
    printf '%s\n' "${health_output}"
    if [[ ${fail_on_health_issues} -eq 1 && "${health_output}" == *"AAS_HEALTH NEEDS_ACTION"* ]]; then
      echo "error: agentic_health reported NEEDS_ACTION." >&2
      exit 1
    fi
  fi
else
  echo "[3/3] Skipped health summary"
fi

echo "Scope preflight complete."
