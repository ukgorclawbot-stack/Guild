#!/usr/bin/env python3
"""
Merge distillation JSONL files and optionally emit Parquet.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable, List, Dict, Any


def _read_jsonl(paths: Iterable[Path]) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for path in paths:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


def _write_jsonl(path: Path, records: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")


def _write_parquet(path: Path, records: List[Dict[str, Any]]) -> None:
    try:
        import pandas as pd
    except ImportError as exc:
        raise RuntimeError("pandas is required for Parquet export") from exc

    try:
        import pyarrow  # noqa: F401
    except ImportError as exc:
        raise RuntimeError("pyarrow is required for Parquet export") from exc

    df = pd.json_normalize(records)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def main() -> int:
    parser = argparse.ArgumentParser(description="Merge distillation dataset files.")
    parser.add_argument(
        "--inputs",
        default="guild/data/merlin_distill_seed.jsonl",
        help="Comma-separated JSONL inputs",
    )
    parser.add_argument(
        "--output-jsonl",
        default="guild/data/merlin_distill_merged.jsonl",
        help="Output JSONL path",
    )
    parser.add_argument(
        "--output-parquet",
        default="guild/data/merlin_distill_merged.parquet",
        help="Output Parquet path (requires pandas + pyarrow)",
    )
    args = parser.parse_args()

    input_paths = [Path(p.strip()) for p in args.inputs.split(",") if p.strip()]
    records = _read_jsonl(input_paths)
    if not records:
        print("No records found.")
        return 1

    _write_jsonl(Path(args.output_jsonl), records)
    try:
        _write_parquet(Path(args.output_parquet), records)
    except RuntimeError as exc:
        print(f"Parquet export skipped: {exc}")
        print("Install: pip install pandas pyarrow")
        return 0

    print(f"Wrote {args.output_jsonl} and {args.output_parquet}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
