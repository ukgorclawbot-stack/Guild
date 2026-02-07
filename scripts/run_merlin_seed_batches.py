#!/usr/bin/env python3
"""
Run single-teacher seed batches for Merlin/MerlinLite.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
import sys
from pathlib import Path
from typing import List


def _load_teachers(config_path: Path) -> List[str]:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    teachers = config.get("teachers", [])
    return [t for t in teachers if t]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run single-teacher seed batches.")
    parser.add_argument(
        "--endpoint",
        default="http://127.0.0.1:1234",
        help="LM Studio base URL",
    )
    parser.add_argument(
        "--teachers",
        default="from-config",
        help="Comma-separated teachers or 'from-config'",
    )
    parser.add_argument(
        "--config",
        default="guild/config/model_routing.json",
        help="Model routing config",
    )
    parser.add_argument(
        "--prompt-set",
        default="scripts/eval/prompts_guild.json",
        help="Prompt set JSON",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="Repeat prompts N times per teacher",
    )
    parser.add_argument(
        "--max-prompts",
        type=int,
        default=0,
        help="Limit prompts per teacher (0 = all)",
    )
    parser.add_argument(
        "--category",
        default="",
        help="Filter prompts by category",
    )
    parser.add_argument(
        "--output-dir",
        default="guild/data",
        help="Directory for output files",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append to per-teacher outputs",
    )
    parser.add_argument(
        "--sleep",
        type=float,
        default=0.0,
        help="Sleep between prompts",
    )
    parser.add_argument(
        "--resource-aware",
        action="store_true",
        help="Pause when CPU/memory exceeds thresholds",
    )
    parser.add_argument("--cpu-max", type=float, default=85.0)
    parser.add_argument("--mem-max", type=float, default=85.0)
    parser.add_argument("--resource-wait", type=float, default=5.0)
    parser.add_argument(
        "--delay",
        type=float,
        default=5.0,
        help="Delay between teachers",
    )
    args = parser.parse_args()

    if args.teachers.strip().lower() == "from-config":
        config_path = Path(args.config)
        if not config_path.exists():
            print(f"Config not found: {config_path}")
            return 1
        teachers = _load_teachers(config_path)
    else:
        teachers = [t.strip() for t in args.teachers.split(",") if t.strip()]

    if not teachers:
        print("No teachers selected.")
        return 1

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    for teacher in teachers:
        safe = teacher.replace("/", "_")
        output = output_dir / f"merlin_distill_seed_{safe}.jsonl"

        cmd = [
            sys.executable,
            str(Path(__file__).parent / "seed_merlin_distillation.py"),
            "--endpoint",
            args.endpoint,
            "--teacher",
            teacher,
            "--prompt-set",
            args.prompt_set,
            "--output",
            str(output),
            "--repeat",
            str(args.repeat),
        ]
        if args.append:
            cmd.append("--append")
        if args.max_prompts:
            cmd.extend(["--max-prompts", str(args.max_prompts)])
        if args.category:
            cmd.extend(["--category", args.category])
        if args.sleep:
            cmd.extend(["--sleep", str(args.sleep)])
        if args.resource_aware:
            cmd.append("--resource-aware")
            cmd.extend(["--cpu-max", str(args.cpu_max)])
            cmd.extend(["--mem-max", str(args.mem_max)])
            cmd.extend(["--resource-wait", str(args.resource_wait)])

        print(f"\n=== Teacher: {teacher} ===")
        print(" ".join(cmd))
        result = subprocess.run(cmd, check=False)
        if result.returncode != 0:
            print(f"Failed teacher run: {teacher}")

        if args.delay and args.delay > 0:
            time.sleep(args.delay)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
