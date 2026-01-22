#!/usr/bin/env bash
set -euo pipefail

if command -v docker >/dev/null 2>&1; then
  exec docker "$@"
fi

if [ -n "${WSL_INTEROP:-}" ]; then
  docker_exe="/mnt/c/Program Files/Docker/Docker/resources/bin/docker.exe"
  if [ -x "$docker_exe" ]; then
    if "$docker_exe" "$@"; then
      exit 0
    else
      rc=$?
      if [ "$rc" -ne 126 ] && [ "$rc" -ne 127 ]; then
        exit "$rc"
      fi
    fi
  fi

  if [ -x /mnt/c/Windows/System32/cmd.exe ]; then
    if /mnt/c/Windows/System32/cmd.exe /c docker "$@"; then
      exit 0
    else
      rc=$?
      if [ "$rc" -ne 126 ] && [ "$rc" -ne 127 ]; then
        exit "$rc"
      fi
    fi
  fi
fi

cat <<'EOF'
docker CLI not found.
- Install Docker (Linux) or enable Docker Desktop WSL integration.
- If you expect Windows interop, ensure /etc/wsl.conf has:
  [interop]
  enabled=true
  appendWindowsPath=true
Then restart WSL.
EOF
exit 127
