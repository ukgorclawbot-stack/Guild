#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_PATH="$ROOT_DIR/nats/bin/nats-server"
PID_FILE="$ROOT_DIR/nats/nats.pid"
LOG_DIR="$ROOT_DIR/logs"
LOG_FILE="$LOG_DIR/nats.log"
CONFIG_FILE="$ROOT_DIR/nats/nats.local.conf"
DATA_DIR="$ROOT_DIR/nats/data/jetstream"

if [ ! -x "$BIN_PATH" ]; then
  "$ROOT_DIR/scripts/install_nats_server.sh"
fi

if [ -f "$PID_FILE" ]; then
  pid="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    echo "NATS already running (pid $pid)"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

if [ -z "${NATS_AUTH_TOKEN:-}" ]; then
  if [ -f "$ROOT_DIR/.env" ]; then
    NATS_AUTH_TOKEN="$(
      python3 - <<'PY'
from pathlib import Path
value = ""
for line in Path(".env").read_text(encoding="utf-8").splitlines():
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        continue
    key, raw = line.split("=", 1)
    if key == "NATS_AUTH_TOKEN":
        value = raw.strip().strip('"').strip("'")
        break
print(value)
PY
    )"
  fi
fi

if [ -z "${NATS_AUTH_TOKEN:-}" ]; then
  echo "NATS_AUTH_TOKEN is not set. Add it to .env or export it before starting."
  exit 1
fi

export NATS_AUTH_TOKEN
mkdir -p "$LOG_DIR" "$DATA_DIR"

nohup "$BIN_PATH" -c "$CONFIG_FILE" >"$LOG_FILE" 2>&1 &
echo $! > "$PID_FILE"

echo "NATS started (pid $(cat "$PID_FILE"))"
echo "Logs: $LOG_FILE"
