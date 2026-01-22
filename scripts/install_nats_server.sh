#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NATS_VERSION="${NATS_VERSION:-2.10.22}"
ARCH="linux-amd64"
URL="https://github.com/nats-io/nats-server/releases/download/v${NATS_VERSION}/nats-server-v${NATS_VERSION}-${ARCH}.tar.gz"

BIN_DIR="$ROOT_DIR/nats/bin"
BIN_PATH="$BIN_DIR/nats-server"
TMP_DIR="$ROOT_DIR/nats/.tmp"

mkdir -p "$BIN_DIR" "$TMP_DIR"

if [ -x "$BIN_PATH" ]; then
  echo "nats-server already installed at $BIN_PATH"
  exit 0
fi

ARCHIVE="$TMP_DIR/nats-server.tar.gz"
echo "Downloading NATS server v${NATS_VERSION}..."
curl -fL "$URL" -o "$ARCHIVE"

tar -xzf "$ARCHIVE" -C "$TMP_DIR"
EXTRACTED_DIR="$TMP_DIR/nats-server-v${NATS_VERSION}-${ARCH}"
if [ ! -d "$EXTRACTED_DIR" ]; then
  echo "Unexpected archive layout in $ARCHIVE"
  exit 1
fi

mv "$EXTRACTED_DIR/nats-server" "$BIN_PATH"
chmod +x "$BIN_PATH"

rm -rf "$EXTRACTED_DIR" "$ARCHIVE"

echo "Installed nats-server to $BIN_PATH"
