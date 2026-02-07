#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTEST_BIN="${PYTEST_BIN:-$ROOT_DIR/.venv/bin/pytest}"

if [[ ! -x "$PYTEST_BIN" ]]; then
  echo "pytest not found at $PYTEST_BIN" >&2
  exit 1
fi

"$PYTEST_BIN" -o addopts='' -s -W default "$@"
