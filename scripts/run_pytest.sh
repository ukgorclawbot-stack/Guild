#!/usr/bin/env bash
set -euo pipefail

tmp_candidate="${TMPDIR:-${TEMP:-${TMP:-}}}"
if [[ -n "${WSL_DISTRO_NAME:-}" && "${tmp_candidate}" == /mnt/* ]]; then
  export TMPDIR="/tmp"
  export TEMP="/tmp"
  export TMP="/tmp"
fi

python_bin=".venv/bin/python"
if [[ ! -x "${python_bin}" ]]; then
  if command -v python3 >/dev/null 2>&1; then
    python_bin="$(command -v python3)"
  else
    python_bin="$(command -v python)"
  fi
fi

exec "${python_bin}" -m pytest "$@"
