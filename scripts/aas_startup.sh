#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "Starting Aaroneous Automation Suite (full stack)..."
cd "${PROJECT_ROOT}"

if [ -f ".env" ]; then
  set -a
  # shellcheck disable=SC1091
  . ".env"
  set +a
fi

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment (.venv)..."
  python3 -m venv .venv
fi

PYTHON_EXE="${PROJECT_ROOT}/.venv/bin/python"
if [ ! -x "${PYTHON_EXE}" ] && [ -x "${PROJECT_ROOT}/.venv_wsl/bin/python" ]; then
  PYTHON_EXE="${PROJECT_ROOT}/.venv_wsl/bin/python"
fi
if [ ! -x "${PYTHON_EXE}" ]; then
  echo "Virtual environment python not found. Install Python 3 and try again."
  exit 1
fi

VENV_ROOT="$(cd "$(dirname "${PYTHON_EXE}")/.." && pwd)"
if [ ! -d "${VENV_ROOT}/lib" ]; then
  echo "Installing dependencies..."
  "${VENV_ROOT}/bin/pip" install -r "${PROJECT_ROOT}/requirements.txt"
fi

"${PYTHON_EXE}" scripts/aas_boot_all.py
