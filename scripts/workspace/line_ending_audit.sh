#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
REPO_ROOT="${DEFAULT_REPO_ROOT}"

if [[ $# -gt 0 && "${1:-}" != "--" ]]; then
  REPO_ROOT="$1"
  shift
fi

if [[ "${1:-}" == "--" ]]; then
  shift
fi

if [[ $# -eq 0 ]]; then
  scopes=("docs/planning" "core/comm" "scripts/workspace" "tests")
else
  scopes=("$@")
fi

python3 - "${REPO_ROOT}" "${scopes[@]}" <<'PY'
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
scopes = sys.argv[2:]

if not (repo / ".git").exists():
    raise SystemExit(f"not a git repo: {repo}")

files: list[Path] = []
for scope in scopes:
    cp = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "--", scope],
        capture_output=True,
        text=True,
        check=False,
    )
    for raw in cp.stdout.splitlines():
        if raw:
            files.append(repo / raw)

seen = set()
ordered_files: list[Path] = []
for fp in files:
    if fp in seen:
        continue
    seen.add(fp)
    ordered_files.append(fp)

checked = 0
crlf_only = 0
mixed = 0
binary = 0
allowed_crlf = 0
sample: list[str] = []
windows_crlf_ext = {".ps1", ".bat", ".cmd", ".sln", ".csproj", ".props", ".targets"}

for path in ordered_files:
    if not path.is_file():
        continue
    data = path.read_bytes()
    if b"\x00" in data:
        binary += 1
        continue
    checked += 1
    has_crlf = b"\r\n" in data
    # Detect line-feed bytes not part of CRLF pairs.
    lone_lf = b"\n" in data.replace(b"\r\n", b"")
    # Detect carriage returns not part of CRLF pairs.
    lone_cr = b"\r" in data.replace(b"\r\n", b"")
    if has_crlf and not lone_lf and not lone_cr:
        if path.suffix.lower() in windows_crlf_ext:
            allowed_crlf += 1
        else:
            crlf_only += 1
            if len(sample) < 20:
                sample.append(str(path.relative_to(repo)))
    elif has_crlf and (lone_lf or lone_cr):
        mixed += 1
        if len(sample) < 20:
            sample.append(str(path.relative_to(repo)))

print(f"line-ending audit: {repo}")
print(f"scopes: {', '.join(scopes)}")
print(f"text_files_checked: {checked}")
print(f"binary_files_skipped: {binary}")
print(f"crlf_or_mixed: {crlf_only + mixed} (crlf_only={crlf_only}, mixed={mixed})")
print(f"allowed_crlf_by_policy: {allowed_crlf}")

if sample:
    print("sample_paths:")
    for item in sample:
        print(f"- {item}")
PY
