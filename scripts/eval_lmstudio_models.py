#!/usr/bin/env python3
"""
Minimal LM Studio evaluation harness for model routing.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

# Add repo root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.config import load_config


def _load_prompt_set(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _list_models(endpoint: str) -> List[str]:
    response = requests.get(f"{endpoint}/v1/models", timeout=10)
    response.raise_for_status()
    data = response.json()
    return [item.get("id") for item in data.get("data", []) if item.get("id")]


def _chat_completion(
    endpoint: str,
    model: str,
    messages: List[Dict[str, str]],
    max_tokens: int,
    temperature: float,
) -> Tuple[str, Dict[str, Any]]:
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }
    response = requests.post(
        f"{endpoint}/v1/chat/completions",
        json=payload,
        timeout=120,
    )
    response.raise_for_status()
    data = response.json()
    content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    usage = data.get("usage", {}) or {}
    return content, usage


def _judge_response(
    endpoint: str,
    judge_model: str,
    prompt: str,
    response: str,
    max_tokens: int,
    temperature: float,
) -> Optional[Dict[str, Any]]:
    system = (
        "You are a strict evaluation judge. Score the response for correctness, "
        "instruction following, and clarity. Return ONLY JSON."
    )
    user = (
        "Task:\n"
        f"{prompt}\n\n"
        "Response:\n"
        f"{response}\n\n"
        'Return JSON: {"score": 0-10, "adheres": true/false, "notes": "..."}'
    )
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    try:
        content, _usage = _chat_completion(
            endpoint,
            judge_model,
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )
    except Exception:
        return None

    parsed = _extract_json(content)
    if not isinstance(parsed, dict):
        return None
    score = parsed.get("score")
    adheres = parsed.get("adheres")
    notes = parsed.get("notes")
    if not isinstance(score, (int, float)):
        return None
    return {"score": float(score), "adheres": bool(adheres), "notes": notes}


def _extract_json(text: str) -> Optional[Any]:
    text = text.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Attempt to extract the first JSON object/array substring.
    start_obj = text.find("{")
    start_arr = text.find("[")
    starts = [idx for idx in [start_obj, start_arr] if idx >= 0]
    if not starts:
        return None
    start = min(starts)
    end = text.rfind("}" if text[start] == "{" else "]")
    if end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None


def _get_path_value(data: Any, path: str) -> Any:
    current = data
    for part in path.split("."):
        if isinstance(current, list):
            try:
                idx = int(part)
            except ValueError:
                return None
            if idx < 0 or idx >= len(current):
                return None
            current = current[idx]
        elif isinstance(current, dict):
            if part not in current:
                return None
            current = current[part]
        else:
            return None
    return current


def _count_bullets(text: str) -> int:
    return len(
        [line for line in text.splitlines() if line.lstrip().startswith(("-", "*"))]
    )


def _run_checks(checks: List[Dict[str, Any]], text: str) -> Tuple[int, int, List[str]]:
    passed = 0
    total = len(checks)
    failures: List[str] = []
    parsed_json = None

    for check in checks:
        ctype = check.get("type")
        if ctype == "json":
            parsed_json = _extract_json(text)
            if parsed_json is not None:
                passed += 1
            else:
                failures.append("json")
        elif ctype == "json_keys":
            parsed_json = parsed_json or _extract_json(text)
            keys = check.get("keys", [])
            if isinstance(parsed_json, dict) and all(k in parsed_json for k in keys):
                passed += 1
            else:
                failures.append("json_keys")
        elif ctype == "json_value":
            parsed_json = parsed_json or _extract_json(text)
            expected = check.get("equals")
            path = check.get("path", "")
            value = (
                _get_path_value(parsed_json, path) if parsed_json is not None else None
            )
            if value == expected:
                passed += 1
            else:
                failures.append("json_value")
        elif ctype == "json_list":
            parsed_json = parsed_json or _extract_json(text)
            expected = check.get("equals", [])
            if isinstance(parsed_json, list) and parsed_json == expected:
                passed += 1
            else:
                failures.append("json_list")
        elif ctype == "contains":
            keywords = [str(k).lower() for k in check.get("keywords", [])]
            lowered = text.lower()
            if all(keyword in lowered for keyword in keywords):
                passed += 1
            else:
                failures.append("contains")
        elif ctype == "number":
            expected = check.get("equals")
            if (
                re.fullmatch(r"[+-]?\d+", text.strip())
                and int(text.strip()) == expected
            ):
                passed += 1
            else:
                failures.append("number")
        elif ctype == "one_sentence":
            stripped = text.strip()
            sentence_marks = sum(stripped.count(ch) for ch in ".!?")
            if stripped and "\n" not in stripped and sentence_marks <= 1:
                passed += 1
            else:
                failures.append("one_sentence")
        elif ctype == "word_count":
            min_count = int(check.get("min", 0))
            max_count = int(check.get("max", 9999))
            count = len([w for w in re.split(r"\s+", text.strip()) if w])
            if min_count <= count <= max_count:
                passed += 1
            else:
                failures.append("word_count")
        elif ctype == "bullets":
            expected = int(check.get("count", 0))
            if _count_bullets(text) == expected:
                passed += 1
            else:
                failures.append("bullets")
        else:
            total -= 1

    return passed, total, failures


def _safe_tokens(usage: Dict[str, Any], text: str) -> Tuple[int, int]:
    prompt_tokens = int(usage.get("prompt_tokens", 0))
    completion_tokens = int(usage.get("completion_tokens", 0))
    if completion_tokens == 0:
        completion_tokens = max(1, len(text.split()))
    return prompt_tokens, completion_tokens


def main() -> int:
    parser = argparse.ArgumentParser(description="LM Studio model evaluation harness")
    parser.add_argument(
        "--endpoint",
        default=None,
        help="LM Studio base URL (default from config or LM_STUDIO_URL)",
    )
    parser.add_argument(
        "--models",
        default="all",
        help="Comma-separated model ids or 'all'",
    )
    parser.add_argument(
        "--prompt-set",
        default="scripts/eval/prompts.json",
        help="Path to prompt set JSON",
    )
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument(
        "--judge-models",
        default="",
        help="Comma-separated judge models (optional)",
    )
    parser.add_argument("--judge-max-tokens", type=int, default=128)
    parser.add_argument("--judge-temperature", type=float, default=0.0)
    parser.add_argument(
        "--output",
        default="artifacts/lmstudio_eval_results.json",
        help="Output JSON file for results",
    )
    parser.add_argument(
        "--save-responses",
        default="",
        help="Optional JSONL file to save prompt/response pairs",
    )
    args = parser.parse_args()

    config = load_config(use_db=False)
    endpoint = (
        args.endpoint
        or os.getenv("LM_STUDIO_URL")
        or getattr(config, "lm_studio_url", None)
        or "http://localhost:1234"
    ).rstrip("/")

    prompt_path = Path(args.prompt_set)
    if not prompt_path.exists():
        print(f"Prompt set not found: {prompt_path}")
        return 1

    prompt_set = _load_prompt_set(prompt_path)
    prompts = prompt_set.get("prompts", [])
    if not prompts:
        print("Prompt set is empty.")
        return 1

    try:
        available_models = _list_models(endpoint)
    except Exception as exc:
        print(f"Failed to list models from {endpoint}: {exc}")
        return 1

    if args.models.strip().lower() == "all":
        models = available_models
    else:
        requested = [m.strip() for m in args.models.split(",") if m.strip()]
        models = [m for m in requested if m in available_models]
        missing = [m for m in requested if m not in available_models]
        if missing:
            print(f"Skipping unknown models: {', '.join(missing)}")

    if not models:
        print("No models selected.")
        return 1

    judge_models: List[str] = []
    if args.judge_models:
        requested_judges = [
            m.strip() for m in args.judge_models.split(",") if m.strip()
        ]
        judge_models = [m for m in requested_judges if m in available_models]
        missing = [m for m in requested_judges if m not in available_models]
        if missing:
            print(f"Skipping unknown judge models: {', '.join(missing)}")

    results: Dict[str, Any] = {
        "endpoint": endpoint,
        "models": {},
        "summary": {},
    }

    response_log = None
    if args.save_responses:
        response_log = Path(args.save_responses)
        response_log.parent.mkdir(parents=True, exist_ok=True)
        if response_log.exists():
            response_log.unlink()

    for model in models:
        model_result = {
            "model": model,
            "prompts": [],
            "avg_latency_ms": 0.0,
            "avg_tokens_per_sec": 0.0,
            "quality_score": 0.0,
        }
        total_latency = 0.0
        total_tps = 0.0
        total_checks = 0
        total_passed = 0
        total_quality = 0.0
        total_quality_count = 0

        for prompt in prompts:
            prompt_id = prompt.get("id")
            category = prompt.get("category", "general")
            prompt_text = prompt.get("prompt", "")
            system_text = prompt.get("system")
            checks = prompt.get("checks", [])
            prompt_runs = []

            messages = []
            if system_text:
                messages.append({"role": "system", "content": system_text})
            messages.append({"role": "user", "content": prompt_text})

            for _ in range(max(1, args.runs)):
                started = time.time()
                try:
                    content, usage = _chat_completion(
                        endpoint,
                        model,
                        messages,
                        max_tokens=args.max_tokens,
                        temperature=args.temperature,
                    )
                    latency = (time.time() - started) * 1000
                    prompt_tokens, completion_tokens = _safe_tokens(usage, content)
                    tokens_per_sec = (
                        completion_tokens / (latency / 1000) if latency > 0 else 0
                    )
                    passed, total, failures = _run_checks(checks, content)
                    total_checks += total
                    total_passed += passed
                    total_latency += latency
                    total_tps += tokens_per_sec
                    judge_scores: List[Dict[str, Any]] = []
                    judge_score = None
                    if judge_models:
                        for judge_model in judge_models:
                            judgment = _judge_response(
                                endpoint,
                                judge_model,
                                prompt_text,
                                content,
                                max_tokens=args.judge_max_tokens,
                                temperature=args.judge_temperature,
                            )
                            if judgment:
                                judge_scores.append({"model": judge_model, **judgment})
                        if judge_scores:
                            judge_score = sum(j["score"] for j in judge_scores) / (
                                10 * len(judge_scores)
                            )

                    quality_checks = None
                    if total:
                        quality_checks = passed / total
                    quality_values = [
                        v for v in [quality_checks, judge_score] if v is not None
                    ]
                    quality = (
                        sum(quality_values) / len(quality_values)
                        if quality_values
                        else None
                    )
                    if quality is not None:
                        total_quality += quality
                        total_quality_count += 1

                    prompt_runs.append(
                        {
                            "response": content,
                            "latency_ms": latency,
                            "prompt_tokens": prompt_tokens,
                            "completion_tokens": completion_tokens,
                            "tokens_per_sec": tokens_per_sec,
                            "checks_total": total,
                            "checks_passed": passed,
                            "failures": failures,
                            "quality_checks": quality_checks,
                            "judge_score": judge_score,
                            "judge_scores": judge_scores,
                            "quality": quality,
                        }
                    )

                    if response_log:
                        record = {
                            "model": model,
                            "prompt_id": prompt_id,
                            "category": category,
                            "prompt": prompt_text,
                            "response": content,
                        }
                        response_log.open("a", encoding="utf-8").write(
                            json.dumps(record) + "\n"
                        )
                except Exception as exc:
                    latency = (time.time() - started) * 1000
                    prompt_runs.append(
                        {
                            "error": str(exc),
                            "latency_ms": latency,
                            "checks_total": 0,
                            "checks_passed": 0,
                        }
                    )

            model_result["prompts"].append(
                {
                    "id": prompt_id,
                    "category": category,
                    "runs": prompt_runs,
                }
            )

        run_count = len(prompts) * max(1, args.runs)
        if run_count:
            model_result["avg_latency_ms"] = total_latency / run_count
            model_result["avg_tokens_per_sec"] = total_tps / run_count
        if total_quality_count:
            model_result["quality_score"] = total_quality / total_quality_count
        elif total_checks:
            model_result["quality_score"] = total_passed / total_checks

        results["models"][model] = model_result

    # Build category routing summary.
    category_scores: Dict[str, Dict[str, float]] = {}
    for model, model_result in results["models"].items():
        for prompt in model_result["prompts"]:
            category = prompt["category"]
            for run in prompt["runs"]:
                quality = run.get("quality")
                if quality is None:
                    continue
                category_scores.setdefault(category, {}).setdefault(model, []).append(
                    quality
                )

    routing: Dict[str, List[str]] = {}
    for category, score_map in category_scores.items():
        scored = []
        for model, scores in score_map.items():
            avg_score = sum(scores) / len(scores)
            avg_latency = results["models"][model]["avg_latency_ms"]
            scored.append((avg_score, avg_latency, model))
        scored.sort(key=lambda item: (-item[0], item[1]))
        routing[category] = [item[2] for item in scored]

    results["summary"]["routing"] = routing

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Console summary
    print("\nMODEL SUMMARY")
    print("-" * 72)
    for model, model_result in results["models"].items():
        print(
            f"{model:40} "
            f"quality={model_result['quality_score']:.2f} "
            f"latency_ms={model_result['avg_latency_ms']:.0f} "
            f"tps={model_result['avg_tokens_per_sec']:.1f}"
        )

    print("\nROUTING SUGGESTIONS")
    print("-" * 72)
    for category, models in routing.items():
        print(f"{category}: {', '.join(models[:3])}")

    print(f"\nResults saved to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
