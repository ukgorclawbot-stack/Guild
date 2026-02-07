#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: scripts/build_maelstrom.sh [build|run|clean] [--config <Release|Debug>]

Defaults:
  action: build
  config: Release
EOF
}

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT="$ROOT_DIR/Maelstrom/src/ProjectMaelstrom/ProjectMaelstrom.csproj"

DOTNET_BIN=""
if command -v dotnet >/dev/null 2>&1; then
  DOTNET_BIN="dotnet"
elif [[ -x "$HOME/.dotnet/dotnet" ]]; then
  DOTNET_BIN="$HOME/.dotnet/dotnet"
  export DOTNET_ROOT="$HOME/.dotnet"
  export PATH="$DOTNET_ROOT:$PATH"
else
  echo "dotnet not found. Install it or set DOTNET_ROOT." >&2
  exit 1
fi

ACTION="build"
CONFIG="Release"

while [[ $# -gt 0 ]]; do
  case "$1" in
    build|run|clean)
      ACTION="$1"
      shift
      ;;
    -c|--config)
      CONFIG="${2:-}"
      if [[ -z "$CONFIG" ]]; then
        echo "Missing value for --config" >&2
        exit 1
      fi
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

if [[ ! -f "$PROJECT" ]]; then
  echo "Project not found: $PROJECT" >&2
  exit 1
fi

case "$ACTION" in
  build)
    "$DOTNET_BIN" build "$PROJECT" -c "$CONFIG"
    ;;
  clean)
    "$DOTNET_BIN" clean "$PROJECT" -c "$CONFIG"
    ;;
  run)
    "$DOTNET_BIN" run --project "$PROJECT" -c "$CONFIG"
    ;;
  *)
    echo "Unknown action: $ACTION" >&2
    usage
    exit 1
    ;;
esac
