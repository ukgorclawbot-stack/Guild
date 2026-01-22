#!/usr/bin/env python3
"""
Seed a Merlin/MerlinLite distillation dataset using LM Studio teachers.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

try:
    import psutil

    RESOURCE_MONITOR_AVAILABLE = True
except ImportError:
    RESOURCE_MONITOR_AVAILABLE = False


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _chat_completion(
    endpoint: str,
    model: str,
    messages: List[Dict[str, str]],
    max_tokens: int,
    temperature: float,
) -> Tuple[str, Dict[str, Any], float]:
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }
    start = time.time()
    response = requests.post(
        f"{endpoint}/v1/chat/completions",
        json=payload,
        timeout=300,
    )
    response.raise_for_status()
    data = response.json()
    latency_ms = (time.time() - start) * 1000
    content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    usage = data.get("usage", {}) or {}
    return content, usage, latency_ms


def _infer_difficulty(category: str) -> str:
    if category in {"format", "chat"}:
        return "easy"
    if category in {"code", "reasoning"}:
        return "medium"
    return "hard"


def _wait_for_resources(cpu_max: float, mem_max: float, wait_seconds: float) -> None:
    if not RESOURCE_MONITOR_AVAILABLE:
        return

    while True:
        cpu = psutil.cpu_percent(interval=0.2)
        mem = psutil.virtual_memory().percent
        if (cpu_max and cpu > cpu_max) or (mem_max and mem > mem_max):
            print(
                f"Resource high (cpu {cpu:.1f}%, mem {mem:.1f}%), sleeping {wait_seconds:.1f}s"
            )
            time.sleep(wait_seconds)
            continue
        return


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Merlin distillation dataset")
    parser.add_argument(
        "--endpoint",
        default=os.getenv("LM_STUDIO_URL", "http://127.0.0.1:1234"),
        help="LM Studio base URL",
    )
    parser.add_argument(
        "--teachers",
        default="from-config",
        help="Comma-separated teacher models or 'from-config'",
    )
    parser.add_argument(
        "--teacher",
        default="",
        help="Single teacher model (overrides --teachers)",
    )
    parser.add_argument(
        "--config",
        default="guild/config/model_routing.json",
        help="Model routing config (for teachers)",
    )
    parser.add_argument(
        "--prompt-set",
        default="scripts/eval/prompts.json",
        help="Prompt set JSON",
    )
    parser.add_argument(
        "--category",
        default="",
        help="Filter prompts by category",
    )
    parser.add_argument(
        "--prompt-ids",
        default="",
        help="Comma-separated prompt ids to include",
    )
    parser.add_argument(
        "--max-prompts",
        type=int,
        default=0,
        help="Limit number of prompts (0 = all)",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="Repeat the prompt set N times (for large runs)",
    )
    parser.add_argument(
        "--output",
        default="guild/data/merlin_distill_seed.jsonl",
        help="Output JSONL path",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append to output instead of overwriting",
    )
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument(
        "--sleep", type=float, default=0.0, help="Sleep between prompts"
    )
    parser.add_argument(
        "--resource-aware",
        action="store_true",
        help="Pause when CPU/memory exceeds thresholds",
    )
    parser.add_argument("--cpu-max", type=float, default=85.0)
    parser.add_argument("--mem-max", type=float, default=85.0)
    parser.add_argument("--resource-wait", type=float, default=5.0)
    args = parser.parse_args()

    endpoint = args.endpoint.rstrip("/")
    prompt_set_path = Path(args.prompt_set)
    if not prompt_set_path.exists():
        print(f"Prompt set not found: {prompt_set_path}")
        return 1

    prompt_set = _load_json(prompt_set_path)
    prompts = prompt_set.get("prompts", [])
    if not prompts:
        print("Prompt set is empty.")
        return 1

    if args.category:
        prompts = [p for p in prompts if p.get("category") == args.category]
    if args.prompt_ids:
        allowed = {p.strip() for p in args.prompt_ids.split(",") if p.strip()}
        prompts = [p for p in prompts if p.get("id") in allowed]
    if args.max_prompts and args.max_prompts > 0:
        prompts = prompts[: args.max_prompts]
    if args.repeat and args.repeat > 1:
        prompts = prompts * args.repeat

    teachers: List[str] = []
    if args.teacher:
        teachers = [args.teacher.strip()]
    elif args.teachers.strip().lower() == "from-config":
        config_path = Path(args.config)
        if not config_path.exists():
            print(f"Config not found: {config_path}")
            return 1
        config = _load_json(config_path)
        teachers = config.get("teachers", [])
    else:
        teachers = [t.strip() for t in args.teachers.split(",") if t.strip()]

    if not teachers:
        print("No teachers selected.")
        return 1

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists() and not args.append:
        output_path.unlink()

    run_id = time.strftime("%Y%m%d-%H%M%S")

    for prompt in prompts:
        if args.resource_aware:
            _wait_for_resources(args.cpu_max, args.mem_max, args.resource_wait)
        prompt_id = prompt.get("id", "unknown")
        category = prompt.get("category", "chat")
        system_prompt = prompt.get("system")
        user_prompt = prompt.get("prompt", "")

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})

        teacher_responses = []
        for model in teachers:
            try:
                content, usage, latency_ms = _chat_completion(
                    endpoint,
                    model,
                    messages,
                    max_tokens=args.max_tokens,
                    temperature=args.temperature,
                )
                teacher_responses.append(
                    {
                        "model": model,
                        "response": content,
                        "prompt_tokens": int(usage.get("prompt_tokens", 0)),
                        "completion_tokens": int(usage.get("completion_tokens", 0)),
                        "latency_ms": latency_ms,
                        "checks": {"passed": 0, "total": 0},
                        "judge_scores": [],
                    }
                )
            except Exception as exc:
                teacher_responses.append(
                    {
                        "model": model,
                        "response": "",
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "latency_ms": 0.0,
                        "checks": {"passed": 0, "total": 0},
                        "judge_scores": [],
                        "error": str(exc),
                    }
                )

        selection_model = teacher_responses[0]["model"] if teacher_responses else ""
        selection_response = (
            teacher_responses[0]["response"] if teacher_responses else ""
        )
        rationale = "single-teacher" if len(teachers) == 1 else "seed-run (no judge)"

        record = {
            "id": f"{run_id}-{prompt_id}",
            "task_type": category,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "context": None,
            "attachments": [],
            "tools": [],
            "teacher_responses": teacher_responses,
            "selection": {
                "winner_model": selection_model,
                "response": selection_response,
                "rationale": rationale,
            },
            "labels": {
                "difficulty": _infer_difficulty(category),
                "style": "neutral",
                "safety": "safe",
            },
            "metadata": {
                "domain": "guild",
                "source": "seed_script",
                "prompt_set": str(prompt_set_path),
                "run_id": run_id,
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        }

        output_path.open("a", encoding="utf-8").write(json.dumps(record) + "\n")
        if args.sleep and args.sleep > 0:
            time.sleep(args.sleep)

    print(f"Wrote {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
