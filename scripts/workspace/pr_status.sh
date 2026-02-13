#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_LIB_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
LIB_ROOT="${1:-${DEFAULT_LIB_ROOT}}"

DOTENV_TOKEN_KEY=""
DOTENV_TOKEN_VALUE=""
DOTENV_TOKEN_FILE=""
AUTH_TOKEN_VALUE=""
AUTH_TOKEN_SOURCE="none"

read_dotenv_token() {
  local file="$1"
  [[ -f "${file}" ]] || return 1
  while IFS= read -r line || [[ -n "${line}" ]]; do
    line="${line#"${line%%[![:space:]]*}"}"
    [[ -z "${line}" || "${line:0:1}" == "#" ]] && continue
    line="${line#export }"
    [[ "${line}" == *"="* ]] || continue
    local key="${line%%=*}"
    local val="${line#*=}"
    key="${key//[[:space:]]/}"
    val="${val#"${val%%[![:space:]]*}"}"
    val="${val%"${val##*[![:space:]]}"}"
    [[ -n "${val}" ]] || continue

    if [[ "${val:0:1}" == '"' && "${val: -1}" == '"' && "${#val}" -ge 2 ]]; then
      val="${val:1:-1}"
    elif [[ "${val:0:1}" == "'" && "${val: -1}" == "'" && "${#val}" -ge 2 ]]; then
      val="${val:1:-1}"
    fi

    case "${key}" in
      GITHUB_TOKEN|GH_TOKEN|GIT_TOKEN)
        DOTENV_TOKEN_KEY="${key}"
        DOTENV_TOKEN_VALUE="${val}"
        DOTENV_TOKEN_FILE="${file}"
        return 0
        ;;
    esac
  done < "${file}"
  return 1
}

resolve_auth_token() {
  if [[ -n "${GITHUB_TOKEN:-}" ]]; then
    AUTH_TOKEN_VALUE="${GITHUB_TOKEN}"
    AUTH_TOKEN_SOURCE="env:GITHUB_TOKEN"
  elif [[ -n "${GH_TOKEN:-}" ]]; then
    AUTH_TOKEN_VALUE="${GH_TOKEN}"
    AUTH_TOKEN_SOURCE="env:GH_TOKEN"
  elif [[ -n "${GIT_TOKEN:-}" ]]; then
    AUTH_TOKEN_VALUE="${GIT_TOKEN}"
    AUTH_TOKEN_SOURCE="env:GIT_TOKEN"
  elif read_dotenv_token "${LIB_ROOT}/.env"; then
    AUTH_TOKEN_VALUE="${DOTENV_TOKEN_VALUE}"
    AUTH_TOKEN_SOURCE="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
  elif read_dotenv_token "${LIB_ROOT}/AaroneousAutomationSuite/.env"; then
    AUTH_TOKEN_VALUE="${DOTENV_TOKEN_VALUE}"
    AUTH_TOKEN_SOURCE="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
  elif read_dotenv_token "${LIB_ROOT}/chatterbox/.env"; then
    AUTH_TOKEN_VALUE="${DOTENV_TOKEN_VALUE}"
    AUTH_TOKEN_SOURCE="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
  elif read_dotenv_token "${LIB_ROOT}/alexa-skills-kit-sdk-for-java/.env"; then
    AUTH_TOKEN_VALUE="${DOTENV_TOKEN_VALUE}"
    AUTH_TOKEN_SOURCE="dotenv:${DOTENV_TOKEN_KEY}@${DOTENV_TOKEN_FILE}"
  fi
}

api_get() {
  local url="$1"
  local -a cmd=(
    curl
    -fsSL
    -H "Accept: application/vnd.github+json"
    -H "X-GitHub-Api-Version: 2022-11-28"
  )
  if [[ -n "${AUTH_TOKEN_VALUE}" ]]; then
    cmd+=(-H "Authorization: Bearer ${AUTH_TOKEN_VALUE}")
  fi
  cmd+=("${url}")
  "${cmd[@]}"
}

parse_pr_line() {
  python3 -c '
import json
import sys

try:
    payload = json.load(sys.stdin)
except Exception:
    print("API_ERROR\tinvalid_json")
    raise SystemExit(0)

if isinstance(payload, dict) and payload.get("message"):
    print("API_ERROR\t" + payload.get("message", "unknown"))
    raise SystemExit(0)

if not isinstance(payload, list):
    print("API_ERROR\tunexpected_response")
    raise SystemExit(0)

if not payload:
    print("NONE")
    raise SystemExit(0)

pr = payload[0]
title = (pr.get("title") or "").replace("\t", " ").replace("\n", " ").strip()
head = pr.get("head") or {}
print(
    "PR\t{count}\t{number}\t{url}\t{title}\t{draft}\t{state}\t{updated}\t{sha}".format(
        count=len(payload),
        number=pr.get("number", ""),
        url=pr.get("html_url", ""),
        title=title,
        draft=str(bool(pr.get("draft", False))).lower(),
        state=pr.get("state", ""),
        updated=pr.get("updated_at", ""),
        sha=head.get("sha", ""),
    )
)
'
}

parse_status_line() {
  python3 -c '
import json
import sys

try:
    payload = json.load(sys.stdin)
except Exception:
    print("API_ERROR\tinvalid_json")
    raise SystemExit(0)

if isinstance(payload, dict) and payload.get("message"):
    print("API_ERROR\t" + payload.get("message", "unknown"))
    raise SystemExit(0)

state = payload.get("state", "unknown")
statuses = payload.get("statuses") or []
total = len(statuses)
print(f"STATUS\t{state}\t{total}")
'
}

parse_checks_line() {
  python3 -c '
import json
import sys

try:
    payload = json.load(sys.stdin)
except Exception:
    print("API_ERROR\tinvalid_json")
    raise SystemExit(0)

if isinstance(payload, dict) and payload.get("message"):
    print("API_ERROR\t" + payload.get("message", "unknown"))
    raise SystemExit(0)

runs = payload.get("check_runs") if isinstance(payload, dict) else None
if runs is None:
    print("CHECKS\t0\t0\t0\t0\t")
    raise SystemExit(0)

total = len(runs)
in_progress = sum(1 for run in runs if run.get("status") != "completed")
failed = sum(
    1
    for run in runs
    if run.get("status") == "completed"
    and run.get("conclusion")
    in {"failure", "timed_out", "cancelled", "action_required", "startup_failure", "stale"}
)
success = sum(
    1
    for run in runs
    if run.get("status") == "completed" and run.get("conclusion") == "success"
)
failed_names = ";".join(
    (run.get("name") or "").replace("\t", " ").replace("\n", " ").strip()
    for run in runs
    if run.get("status") == "completed"
    and run.get("conclusion")
    in {"failure", "timed_out", "cancelled", "action_required", "startup_failure", "stale"}
)
print(f"CHECKS\t{total}\t{in_progress}\t{failed}\t{success}\t{failed_names}")
'
}

resolve_auth_token

echo "pr-status"
echo "root: ${LIB_ROOT}"
echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "auth_source: ${AUTH_TOKEN_SOURCE}"
echo

if ! command -v curl >/dev/null 2>&1; then
  echo "error: curl not found" >&2
  exit 2
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 not found" >&2
  exit 2
fi

targets=(
  "chatterbox|resemble-ai/chatterbox|Aarogaming|master"
  "alexa-skills-kit-sdk-for-java|alexa/alexa-skills-kit-sdk-for-java|Aarogaming|appmod/java-upgrade-20260123071312"
)

for target in "${targets[@]}"; do
  IFS='|' read -r local_repo upstream_repo fork_owner branch <<< "${target}"
  echo "== ${local_repo} =="
  echo "upstream_repo: ${upstream_repo}"
  echo "head: ${fork_owner}:${branch}"

  prs_url="https://api.github.com/repos/${upstream_repo}/pulls?state=open&head=${fork_owner}:${branch}&per_page=1"
  set +e
  prs_json="$(api_get "${prs_url}" 2>/dev/null)"
  prs_rc=$?
  set -e
  if [[ "${prs_rc}" -ne 0 || -z "${prs_json}" ]]; then
    echo "pr_lookup: failed"
    echo "next_action: retry API lookup (network/auth)"
    echo
    continue
  fi

  pr_line="$(printf '%s' "${prs_json}" | parse_pr_line)"
  case "${pr_line}" in
    NONE)
      echo "open_pr_count: 0"
      echo "next_action: open upstream PR from ${fork_owner}/${local_repo}:${branch}"
      echo
      continue
      ;;
    API_ERROR*)
      echo "pr_lookup: ${pr_line#API_ERROR$'\t'}"
      echo "next_action: retry API lookup (network/auth/rate-limit)"
      echo
      continue
      ;;
    PR*)
      IFS=$'\t' read -r _ pr_count pr_number pr_url pr_title pr_draft pr_state pr_updated pr_sha <<< "${pr_line}"
      ;;
    *)
      echo "pr_lookup: parse_error"
      echo "next_action: inspect API payload"
      echo
      continue
      ;;
  esac

  echo "open_pr_count: ${pr_count}"
  echo "pr_number: ${pr_number}"
  echo "pr_url: ${pr_url}"
  echo "pr_title: ${pr_title}"
  echo "pr_state: ${pr_state}"
  echo "pr_draft: ${pr_draft}"
  echo "pr_updated_at: ${pr_updated}"
  echo "head_sha: ${pr_sha}"

  if [[ -z "${pr_sha}" ]]; then
    echo "checks_status: unavailable (missing head sha)"
    echo "next_action: inspect PR head sha"
    echo
    continue
  fi

  status_url="https://api.github.com/repos/${upstream_repo}/commits/${pr_sha}/status"
  checks_url="https://api.github.com/repos/${upstream_repo}/commits/${pr_sha}/check-runs"

  set +e
  status_json="$(api_get "${status_url}" 2>/dev/null)"
  status_rc=$?
  checks_json="$(api_get "${checks_url}" 2>/dev/null)"
  checks_rc=$?
  set -e

  if [[ "${status_rc}" -eq 0 && -n "${status_json}" ]]; then
    status_line="$(printf '%s' "${status_json}" | parse_status_line)"
    if [[ "${status_line}" == STATUS* ]]; then
      IFS=$'\t' read -r _ combined_state status_contexts <<< "${status_line}"
      echo "commit_status: ${combined_state}"
      echo "status_contexts: ${status_contexts}"
    else
      echo "commit_status: unavailable"
      echo "status_contexts: unknown"
    fi
  else
    echo "commit_status: unavailable"
    echo "status_contexts: unknown"
  fi

  if [[ "${checks_rc}" -eq 0 && -n "${checks_json}" ]]; then
    checks_line="$(printf '%s' "${checks_json}" | parse_checks_line)"
    if [[ "${checks_line}" == CHECKS* ]]; then
      IFS=$'\t' read -r _ checks_total checks_in_progress checks_failed checks_success checks_failed_names <<< "${checks_line}"
      echo "check_runs_total: ${checks_total}"
      echo "check_runs_in_progress: ${checks_in_progress}"
      echo "check_runs_failed: ${checks_failed}"
      echo "check_runs_success: ${checks_success}"
      if [[ -n "${checks_failed_names:-}" ]]; then
        echo "failed_check_names: ${checks_failed_names}"
      fi
    else
      echo "check_runs_total: unknown"
    fi
  else
    echo "check_runs_total: unknown"
  fi

  cleanup_only_failures=0
  if [[ "${checks_failed:-0}" =~ ^[0-9]+$ ]] && [[ "${checks_failed}" -gt 0 ]] && [[ -n "${checks_failed_names:-}" ]]; then
    cleanup_only_failures=1
    IFS=';' read -r -a failed_name_list <<< "${checks_failed_names}"
    for failed_name in "${failed_name_list[@]}"; do
      trimmed="${failed_name#"${failed_name%%[![:space:]]*}"}"
      trimmed="${trimmed%"${trimmed##*[![:space:]]}"}"
      if [[ -z "${trimmed}" ]]; then
        continue
      fi
      if [[ "${trimmed}" != "Cleanup artifacts" ]]; then
        cleanup_only_failures=0
        break
      fi
    done
  fi

  if [[ "${pr_state}" != "open" ]]; then
    echo "next_action: reopen or refresh PR branch"
  elif [[ "${cleanup_only_failures}" -eq 1 ]]; then
    echo "next_action: monitor review/merge readiness (cleanup-only failure)"
  elif [[ "${checks_failed:-0}" =~ ^[0-9]+$ ]] && [[ "${checks_failed}" -gt 0 ]]; then
    echo "next_action: address failing checks"
  elif [[ "${checks_in_progress:-0}" =~ ^[0-9]+$ ]] && [[ "${checks_in_progress}" -gt 0 ]]; then
    echo "next_action: wait for check completion"
  elif [[ "${combined_state:-unknown}" == "success" ]]; then
    echo "next_action: monitor review/merge readiness"
  else
    echo "next_action: inspect status contexts for non-success state"
  fi
  echo
done
