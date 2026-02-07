#!/usr/bin/env python3
"""
Run single-teacher seed batches until a target record count is reached.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
import sys
from pathlib import Path
from typing import List


def _count_records(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(
        1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    )


def _prompt_count(prompt_set: Path, category: str, max_prompts: int) -> int:
    data = json.loads(prompt_set.read_text(encoding="utf-8"))
    prompts = data.get("prompts", [])
    if category:
        prompts = [p for p in prompts if p.get("category") == category]
    if max_prompts and max_prompts > 0:
        prompts = prompts[:max_prompts]
    return len(prompts)


def _write_status(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _resolve_teachers(raw: str, config_path: Path) -> List[str]:
    if raw.strip().lower() != "from-config":
        return [t.strip() for t in raw.split(",") if t.strip()]
    if not config_path.exists():
        return []
    config = json.loads(config_path.read_text(encoding="utf-8"))
    teachers = config.get("teachers", [])
    return [t for t in teachers if t]


def _estimate_eta(start_time: float, current_total: int, target: int) -> dict:
    elapsed = time.time() - start_time
    if current_total <= 0:
        return {"eta_seconds": None, "throughput_per_min": 0.0}
    rate_per_sec = current_total / max(elapsed, 1.0)
    remaining = max(target - current_total, 0)
    eta_seconds = int(remaining / rate_per_sec) if rate_per_sec > 0 else None
    throughput_per_min = rate_per_sec * 60
    return {
        "eta_seconds": eta_seconds,
        "throughput_per_min": round(throughput_per_min, 2),
    }


def _estimate_eta_rolling(history: List[dict], target: int) -> dict:
    if len(history) < 2:
        return {"eta_seconds_rolling": None, "throughput_per_min_rolling": 0.0}
    first = history[0]
    last = history[-1]
    delta_total = last["total"] - first["total"]
    delta_time = last["ts"] - first["ts"]
    if delta_time <= 0 or delta_total <= 0:
        return {"eta_seconds_rolling": None, "throughput_per_min_rolling": 0.0}
    rate_per_sec = delta_total / delta_time
    remaining = max(target - last["total"], 0)
    eta_seconds = int(remaining / rate_per_sec) if rate_per_sec > 0 else None
    throughput_per_min = rate_per_sec * 60
    return {
        "eta_seconds_rolling": eta_seconds,
        "throughput_per_min_rolling": round(throughput_per_min, 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Merlin seed batches to a target size."
    )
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
        help="Model routing config (for teachers)",
    )
    parser.add_argument(
        "--prompt-set",
        default="scripts/eval/prompts_guild.json",
        help="Prompt set JSON",
    )
    parser.add_argument(
        "--target",
        type=int,
        default=1000,
        help="Target total records in merged dataset",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="Repeat count per batch run",
    )
    parser.add_argument(
        "--increment",
        type=int,
        default=500,
        help="Progress increment checkpoint size",
    )
    parser.add_argument(
        "--eta-window",
        type=int,
        default=5,
        help="Rolling ETA window (number of updates)",
    )
    parser.add_argument(
        "--category",
        default="",
        help="Filter prompts by category",
    )
    parser.add_argument(
        "--max-prompts",
        type=int,
        default=0,
        help="Limit prompts per run",
    )
    parser.add_argument(
        "--sleep",
        type=float,
        default=0.25,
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
    parser.add_argument(
        "--max-batches",
        type=int,
        default=0,
        help="Optional max batch loops (0 = unlimited)",
    )
    parser.add_argument(
        "--merged-jsonl",
        default="guild/data/merlin_distill_merged.jsonl",
        help="Merged dataset JSONL path",
    )
    parser.add_argument(
        "--merged-parquet",
        default="guild/data/merlin_distill_merged.parquet",
        help="Merged dataset Parquet path",
    )
    parser.add_argument(
        "--notify-on-complete",
        action="store_true",
        help="Send Windows notification when target is reached",
    )
    parser.add_argument(
        "--notify-script",
        default="scripts/windows/notify_merlin_seed_complete.ps1",
        help="PowerShell notification script path",
    )
    parser.add_argument(
        "--status-file",
        default="artifacts/merlin_seed_status.json",
        help="Status file to update for AAS",
    )
    args = parser.parse_args()

    prompt_set = Path(args.prompt_set)
    if not prompt_set.exists():
        print(f"Prompt set not found: {prompt_set}")
        return 1

    batch_prompts = _prompt_count(prompt_set, args.category, args.max_prompts)
    if batch_prompts == 0:
        print("No prompts selected for batch.")
        return 1

    merged_jsonl = Path(args.merged_jsonl)
    merged_parquet = Path(args.merged_parquet)
    status_file = Path(args.status_file)
    teacher_list = _resolve_teachers(args.teachers, Path(args.config))
    current_total = _count_records(merged_jsonl)
    batch_index = 0
    start_time = time.time()
    history: List[dict] = []

    status_context = {
        "endpoint": args.endpoint,
        "teachers": teacher_list or [args.teachers],
        "prompt_set": str(prompt_set),
        "prompt_count": batch_prompts,
        "category": args.category or None,
        "max_prompts": args.max_prompts or None,
        "repeat": args.repeat,
        "sleep": args.sleep,
        "delay": args.delay,
        "resource_aware": bool(args.resource_aware),
        "cpu_max": args.cpu_max if args.resource_aware else None,
        "mem_max": args.mem_max if args.resource_aware else None,
        "resource_wait": args.resource_wait if args.resource_aware else None,
        "merged_jsonl": str(merged_jsonl),
        "merged_parquet": str(merged_parquet),
        "merged_inputs": [
            "guild/data/merlin_distill_seed.jsonl",
            "guild/data/merlin_distill_seed_guild.jsonl",
            "guild/data/merlin_distill_seed_single_vl4b.jsonl",
            "guild/data/merlin_distill_seed_qwen_qwen3-vl-4b.jsonl",
            "guild/data/merlin_distill_seed_qwen_qwen3-next-80b.jsonl",
            "guild/data/merlin_distill_seed_google_gemma-3-27b.jsonl",
            "guild/data/merlin_distill_seed_nousresearch_hermes-4-70b.jsonl",
            "guild/data/merlin_distill_seed_qwen_qwen3-coder-30b.jsonl",
            "guild/data/merlin_distill_seed_qwen_qwen3-vl-30b.jsonl",
        ],
    }

    _write_status(
        status_file,
        {
            "status": "running",
            "target": args.target,
            "increment": args.increment,
            "current_total": current_total,
            "batch_index": batch_index,
            **status_context,
            **_estimate_eta(start_time, current_total, args.target),
            **_estimate_eta_rolling(history, args.target),
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    )

    checkpoint = args.increment
    while current_total < args.target:
        if args.max_batches and batch_index >= args.max_batches:
            break

        batch_index += 1
        print(f"\n=== Batch {batch_index} (current {current_total}/{args.target}) ===")

        cmd = [
            sys.executable,
            str(Path(__file__).parent / "run_merlin_seed_batches.py"),
            "--endpoint",
            args.endpoint,
            "--teachers",
            args.teachers,
            "--prompt-set",
            str(prompt_set),
            "--repeat",
            str(args.repeat),
            "--sleep",
            str(args.sleep),
            "--delay",
            str(args.delay),
            "--append",
        ]
        if args.resource_aware:
            cmd.append("--resource-aware")
            cmd.extend(["--cpu-max", str(args.cpu_max)])
            cmd.extend(["--mem-max", str(args.mem_max)])
            cmd.extend(["--resource-wait", str(args.resource_wait)])
        if args.category:
            cmd.extend(["--category", args.category])
        if args.max_prompts:
            cmd.extend(["--max-prompts", str(args.max_prompts)])

        current_total_before = current_total
        batch_started = time.time()
        result = subprocess.run(cmd, check=False)
        batch_seconds = round(time.time() - batch_started, 2)
        if result.returncode != 0:
            print("Batch run failed; stopping.")
            return result.returncode

        merge_started = time.time()
        merge_cmd = [
            sys.executable,
            str(Path(__file__).parent / "merge_distill_dataset.py"),
            "--inputs",
            ",".join(
                [
                    "guild/data/merlin_distill_seed.jsonl",
                    "guild/data/merlin_distill_seed_guild.jsonl",
                    "guild/data/merlin_distill_seed_single_vl4b.jsonl",
                    "guild/data/merlin_distill_seed_qwen_qwen3-vl-4b.jsonl",
                    "guild/data/merlin_distill_seed_qwen_qwen3-next-80b.jsonl",
                    "guild/data/merlin_distill_seed_google_gemma-3-27b.jsonl",
                    "guild/data/merlin_distill_seed_nousresearch_hermes-4-70b.jsonl",
                    "guild/data/merlin_distill_seed_qwen_qwen3-coder-30b.jsonl",
                    "guild/data/merlin_distill_seed_qwen_qwen3-vl-30b.jsonl",
                ]
            ),
            "--output-jsonl",
            str(merged_jsonl),
            "--output-parquet",
            str(merged_parquet),
        ]
        merge_result = subprocess.run(merge_cmd, check=False)
        if merge_result.returncode != 0:
            print("Merge failed; stopping.")
            return merge_result.returncode

        merge_seconds = round(time.time() - merge_started, 2)
        current_total = _count_records(merged_jsonl)
        current_total_after = current_total
        history.append({"ts": time.time(), "total": current_total})
        if args.eta_window and len(history) > args.eta_window:
            history = history[-args.eta_window :]
        _write_status(
            status_file,
            {
                "status": "running",
                "target": args.target,
                "increment": args.increment,
                "current_total": current_total,
                "batch_index": batch_index,
                "elapsed_seconds": int(time.time() - start_time),
                "last_batch": {
                    "index": batch_index,
                    "return_code": result.returncode,
                    "seconds": batch_seconds,
                    "current_total_before": current_total_before,
                    "current_total_after": current_total_after,
                },
                "last_merge": {
                    "return_code": merge_result.returncode,
                    "seconds": merge_seconds,
                },
                **status_context,
                **_estimate_eta(start_time, current_total, args.target),
                **_estimate_eta_rolling(history, args.target),
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        )
        if args.increment and current_total >= checkpoint:
            print(f"Reached {current_total} records (checkpoint {checkpoint})")
            while current_total >= checkpoint:
                checkpoint += args.increment

    print(f"\nDone. Records: {current_total}")
    _write_status(
        status_file,
        {
            "status": "complete",
            "target": args.target,
            "increment": args.increment,
            "current_total": current_total,
            "batch_index": batch_index,
            "elapsed_seconds": int(time.time() - start_time),
            **status_context,
            **_estimate_eta(start_time, current_total, args.target),
            **_estimate_eta_rolling(history, args.target),
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    )
    if args.notify_on_complete and current_total >= args.target:
        _send_windows_notification(
            Path(args.notify_script),
            f"Merlin distillation reached {current_total} records",
            f"Target {args.target} achieved. Dataset is ready.",
        )
    return 0


def _to_windows_path(path: Path) -> str:
    raw = str(path)
    if raw.startswith("/mnt/") and len(raw) > 6:
        drive = raw[5].upper()
        rest = raw[7:].replace("/", "\\")
        return f"{drive}:\\{rest}"
    return raw


def _send_windows_notification(script_path: Path, title: str, message: str) -> None:
    win_path = _to_windows_path(script_path.resolve())
    cmd = [
        "powershell.exe",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        win_path,
        "-Title",
        title,
        "-Message",
        message,
    ]
    try:
        subprocess.run(cmd, check=False)
    except Exception as exc:
        print(f"Notification failed: {exc}")


if __name__ == "__main__":
    raise SystemExit(main())
