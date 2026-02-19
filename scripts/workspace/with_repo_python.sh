#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "usage: bash scripts/workspace/with_repo_python.sh <command> [args...]" >&2
  exit 2
fi

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
shim_dir="${script_dir}/shims"
export PATH="${shim_dir}:${PATH}"

exec "$@"
