#!/usr/bin/env bash

# Shared helpers to run Windows PowerShell scripts from WSL/Linux shells.

aas_to_windows_path() {
  local path="$1"
  if command -v wslpath >/dev/null 2>&1; then
    wslpath -w "$path"
    return 0
  fi

  if [[ "$path" =~ ^/mnt/([a-zA-Z])/(.*)$ ]]; then
    local drive="${BASH_REMATCH[1]}"
    local rest="${BASH_REMATCH[2]}"
    drive="${drive^^}"
    rest="${rest//\//\\}"
    printf '%s:\\%s\n' "$drive" "$rest"
    return 0
  fi

  if [[ "$path" =~ ^/([a-zA-Z])/(.*)$ ]]; then
    local drive="${BASH_REMATCH[1]}"
    local rest="${BASH_REMATCH[2]}"
    drive="${drive^^}"
    rest="${rest//\//\\}"
    printf '%s:\\%s\n' "$drive" "$rest"
    return 0
  fi

  printf '%s\n' "$path"
}

aas_find_powershell_runner() {
  local candidate=""

  if command -v powershell.exe >/dev/null 2>&1; then
    candidate="powershell.exe"
    if "$candidate" -NoProfile -Command "exit 0" >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  fi

  if [[ -x /mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe ]]; then
    candidate="/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    if "$candidate" -NoProfile -Command "exit 0" >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  fi

  if [[ -x /c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe ]]; then
    candidate="/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    if "$candidate" -NoProfile -Command "exit 0" >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  fi

  if command -v pwsh.exe >/dev/null 2>&1; then
    candidate="pwsh.exe"
    if "$candidate" -NoProfile -Command "exit 0" >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  fi

  if [[ -x /c/Program\ Files/PowerShell/7/pwsh.exe ]]; then
    candidate="/c/Program Files/PowerShell/7/pwsh.exe"
    if "$candidate" -NoProfile -Command "exit 0" >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  fi

  return 1
}

aas_exec_powershell_file() {
  local ps_file="$1"
  shift || true

  if [[ ! -f "$ps_file" ]]; then
    echo "error: script not found: $ps_file" >&2
    return 1
  fi

  local runner
  if ! runner="$(aas_find_powershell_runner)"; then
    echo "error: Windows PowerShell executable not found (expected powershell.exe)." >&2
    return 1
  fi

  local ps_file_win
  ps_file_win="$(aas_to_windows_path "$ps_file")"
  exec "$runner" -NoProfile -ExecutionPolicy Bypass -File "$ps_file_win" "$@"
}
