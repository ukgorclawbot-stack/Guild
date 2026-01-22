#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_FILE="$ROOT_DIR/nats/nats.pid"

if [ ! -f "$PID_FILE" ]; then
  echo "No NATS pid file found."
  exit 0
fi

pid="$(cat "$PID_FILE" 2>/dev/null || true)"
if [ -z "$pid" ]; then
  echo "NATS pid file empty."
  rm -f "$PID_FILE"
  exit 0
fi

if kill -0 "$pid" 2>/dev/null; then
  kill "$pid"
  echo "Stopped NATS (pid $pid)"
else
  echo "NATS not running (pid $pid)"
fi

rm -f "$PID_FILE"
