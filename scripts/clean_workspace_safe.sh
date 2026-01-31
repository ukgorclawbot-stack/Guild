#!/usr/bin/env bash
set -euo pipefail

include_untracked="${1:-}"

args=(clean -fdX)
if [[ "$include_untracked" == "--include-untracked" ]]; then
  args=(clean -fd)
fi

excludes=(
  ".env"
  ".env.backup"
  "guild/"
  "artifacts/guild/"
  "secrets/"
  "*.pem"
  "*.key"
  "*.pfx"
  "*.p12"
  "*.asc"
  "*.gpg"
)

for ex in "${excludes[@]}"; do
  args+=(-e "$ex")
done

echo "Running: git ${args[*]}"
git "${args[@]}"
