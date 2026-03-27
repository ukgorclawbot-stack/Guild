#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = PROJECT_ROOT / "artifacts" / "diagnostics" / "batched_test_ledger.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_python() -> Path:
    candidate = PROJECT_ROOT / ".venv_blackboard" / "Scripts" / "python.exe"
    if candidate.exists():
        return candidate
    return Path(sys.executable)


def _discover_test_files(roots: List[str]) -> List[str]:
    files: List[str] = []
    for root in roots:
        base = PROJECT_ROOT / root
        if not base.exists():
            continue
        files.extend(
            [
                p.relative_to(PROJECT_ROOT).as_posix()
                for p in base.rglob("test_*.py")
                if p.is_file()
            ]
        )
    return sorted(set(files))


def _chunk(items: List[str], batch_size: int) -> List[List[str]]:
    return [items[i : i + batch_size] for i in range(0, len(items), batch_size)]


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run tests in reproducible batches and emit a JSON ledger artifact."
    )
    parser.add_argument(
        "--python",
        default=str(_default_python()),
        help="Python interpreter to use for pytest.",
    )
    parser.add_argument(
        "--include-root",
        action="append",
        default=["tests", "pipeline/tests"],
        help="Root directory to search for test_*.py files. May be provided multiple times.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=15,
        help="Number of test files per batch.",
    )
    parser.add_argument(
        "--maxfail",
        type=int,
        default=1,
        help="Pytest --maxfail value used for each batch.",
    )
    parser.add_argument(
        "--start-at",
        default="",
        help="Optional relative test file path to begin from.",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Output JSON ledger path.",
    )
    parser.add_argument(
        "--list-only",
        action="store_true",
        help="Only list planned batches and write plan artifact.",
    )
    parser.add_argument(
        "--keep-going",
        action="store_true",
        help="Continue running remaining batches even if one fails.",
    )
    parser.add_argument(
        "--pytest-arg",
        action="append",
        default=[],
        help="Additional argument passed to each pytest batch. May be provided multiple times.",
    )
    args = parser.parse_args(argv)

    batch_size = max(1, int(args.batch_size))
    maxfail = max(1, int(args.maxfail))
    python_exec = str(Path(args.python))
    output_path = Path(str(args.output)).expanduser()
    if not output_path.is_absolute():
        output_path = (PROJECT_ROOT / output_path).resolve()

    test_files = _discover_test_files(list(args.include_root))
    start_at = str(args.start_at or "").strip().replace("\\", "/")
    if start_at:
        if start_at not in test_files:
            print(f"[ERROR] --start-at not found in discovered files: {start_at}")
            return 2
        test_files = test_files[test_files.index(start_at) :]

    batches = _chunk(test_files, batch_size)

    ledger: Dict[str, Any] = {
        "schemaName": "BatchedTestLedger",
        "schemaVersion": "1.0.0",
        "startedUtc": _utc_now(),
        "completedUtc": None,
        "projectRoot": str(PROJECT_ROOT),
        "python": python_exec,
        "batchSize": batch_size,
        "maxfail": maxfail,
        "includeRoots": list(args.include_root),
        "startAt": start_at or None,
        "listOnly": bool(args.list_only),
        "keepGoing": bool(args.keep_going),
        "pytestArgs": list(args.pytest_arg),
        "totals": {
            "files": len(test_files),
            "batches": len(batches),
            "batchesPassed": 0,
            "batchesFailed": 0,
            "allPassed": True,
            "exitCode": 0,
        },
        "batchResults": [],
    }

    print(
        f"[INFO] files={len(test_files)} batches={len(batches)} batch_size={batch_size} maxfail={maxfail}"
    )

    if args.list_only:
        for idx, batch in enumerate(batches, 1):
            print(f"[BATCH {idx}/{len(batches)}] {len(batch)} files")
            for file_path in batch:
                print(f"  - {file_path}")
        ledger["completedUtc"] = _utc_now()
        _write_json(output_path, ledger)
        print(f"[OK] Wrote plan artifact: {output_path}")
        return 0

    exit_code = 0
    for idx, batch in enumerate(batches, 1):
        print(f"\n=== Batch {idx}/{len(batches)} ({len(batch)} files) ===")
        cmd = [
            python_exec,
            "-m",
            "pytest",
            "-q",
            "--maxfail",
            str(maxfail),
            *list(args.pytest_arg),
            *batch,
        ]
        started = _utc_now()
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, cwd=PROJECT_ROOT, check=False)
        elapsed = round(time.perf_counter() - t0, 3)
        rc = int(proc.returncode)
        print(f"--- batch {idx} rc={rc} elapsed={elapsed:.1f}s ---")

        record = {
            "index": idx,
            "startedUtc": started,
            "completedUtc": _utc_now(),
            "elapsedSec": elapsed,
            "returnCode": rc,
            "fileCount": len(batch),
            "files": batch,
            "command": cmd,
        }
        ledger["batchResults"].append(record)

        if rc == 0:
            ledger["totals"]["batchesPassed"] += 1
        else:
            ledger["totals"]["batchesFailed"] += 1
            ledger["totals"]["allPassed"] = False
            if exit_code == 0:
                exit_code = rc
            if not args.keep_going:
                break

    ledger["completedUtc"] = _utc_now()
    ledger["totals"]["exitCode"] = int(exit_code)
    _write_json(output_path, ledger)

    if exit_code == 0:
        print(f"\n[OK] All batches passed. Ledger: {output_path}")
    else:
        print(f"\n[FAIL] At least one batch failed. Ledger: {output_path}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
