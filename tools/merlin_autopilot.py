import argparse
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_BASE_URL = os.getenv("AAS_LOCAL_AGENT_BASE_URL", "http://127.0.0.1:8031")
DEFAULT_MODEL = os.getenv("LMSTUDIO_MODEL", "")
DEFAULT_TOKEN = os.getenv("AAS_LOCAL_AGENT_TOKEN", "")

BLOCKED_KEYS = {
    "content",
    "payload",
    "payload_text",
    "payload_bytes",
    "payload_truncated",
    "data",
    "file",
    "files",
    "image",
    "images",
    "audio",
    "bytes",
    "buffer",
    "blob",
}

ALLOWED_ACTIONS = {
    "tool",
    "fs_read",
    "fs_write",
    "note",
}


def _parse_timestamp(value: str | None) -> datetime:
    if not value:
        return datetime.min
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return datetime.min


def _iter_event_files(paths: List[str]) -> Iterable[Path]:
    for raw in paths:
        path = Path(raw)
        if path.is_file():
            yield path
        elif path.is_dir():
            yield from sorted(path.glob("*.jsonl"))


def _load_events(paths: List[str], session_id: Optional[str]) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    for file_path in _iter_event_files(paths):
        for line in file_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("schema") != "MerlinSessionEvent":
                continue
            if session_id and event.get("session_id") != session_id:
                continue
            events.append(event)
    events.sort(key=lambda item: _parse_timestamp(item.get("timestamp")))
    return events


def _truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "...<truncated>"


def _sanitize_value(value: Any, max_chars: int) -> Any:
    if isinstance(value, dict):
        sanitized: Dict[str, Any] = {}
        for key, item in value.items():
            key_lower = str(key).lower()
            if key_lower in BLOCKED_KEYS:
                sanitized[key] = "<redacted>"
            else:
                sanitized[key] = _sanitize_value(item, max_chars)
        return sanitized
    if isinstance(value, list):
        return [_sanitize_value(item, max_chars) for item in value]
    if isinstance(value, str):
        return _truncate(value, max_chars)
    return value


def _summarize_events(
    events: List[Dict[str, Any]],
    max_events: int,
    max_chars: int,
) -> List[Dict[str, Any]]:
    recent = events[-max_events:] if max_events else events
    summary: List[Dict[str, Any]] = []
    for event in recent:
        data = event.get("data", {}) if isinstance(event.get("data"), dict) else {}
        summary.append(
            {
                "timestamp": event.get("timestamp"),
                "type": event.get("event_type"),
                "source": event.get("source", {}),
                "data": _sanitize_value(data, max_chars),
            }
        )
    return summary


def _openai_chat(
    base_url: str,
    token: str,
    session_id: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    url = base_url.rstrip("/") + "/v1/chat/completions"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if session_id:
        headers["X-Merlin-Session-Id"] = session_id
    req = Request(
        url, method="POST", data=json.dumps(payload).encode("utf-8"), headers=headers
    )
    try:
        with urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise SystemExit(f"OpenAI request failed: {exc.code} {detail}")
    except URLError as exc:
        raise SystemExit(f"OpenAI request failed: {exc}")


def _extract_json(text: str) -> Dict[str, Any]:
    if not text:
        raise ValueError("Empty model response")
    if "```" in text:
        parts = text.split("```")
        for chunk in parts:
            chunk = chunk.strip()
            if not chunk:
                continue
            if chunk.startswith("json"):
                chunk = chunk[4:].strip()
            if chunk.startswith("{") and chunk.endswith("}"):
                return json.loads(chunk)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in model response")
    return json.loads(text[start : end + 1])


def _build_prompt(
    goal: str,
    event_summary: List[Dict[str, Any]],
    max_actions: int,
) -> List[Dict[str, Any]]:
    system = (
        "You are Merlin Autopilot. Respond with JSON only. "
        "Return an object with keys: actions (array), rationale (string), warnings (array). "
        "Allowed action types: tool, fs_read, fs_write, note. "
        "For tool: command, timeout_sec. "
        "For fs_read: path, encoding. "
        "For fs_write: path, content, encoding, overwrite. "
        "Avoid destructive commands and do not delete files. "
        f"Limit actions to {max_actions}."
    )
    user = {
        "goal": goal,
        "recent_events": event_summary,
    }
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(user, ensure_ascii=True)},
    ]


def _validate_plan(plan: Dict[str, Any], max_actions: int) -> List[Dict[str, Any]]:
    if not isinstance(plan, dict):
        raise ValueError("Plan must be a JSON object")
    actions = plan.get("actions")
    if not isinstance(actions, list):
        raise ValueError("Plan is missing actions array")
    if len(actions) > max_actions:
        actions = actions[:max_actions]
    validated = []
    for action in actions:
        if not isinstance(action, dict):
            continue
        action_type = action.get("type")
        if action_type not in ALLOWED_ACTIONS:
            continue
        if action_type == "tool" and not action.get("command"):
            continue
        if action_type == "fs_read" and not action.get("path"):
            continue
        if action_type == "fs_write" and not action.get("path"):
            continue
        validated.append(action)
    if not validated:
        raise ValueError("No valid actions found in plan")
    return validated


def _post_json(
    base_url: str,
    token: str,
    session_id: str,
    path: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    url = base_url.rstrip("/") + path
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if session_id:
        headers["X-Merlin-Session-Id"] = session_id
    req = Request(
        url, method="POST", data=json.dumps(payload).encode("utf-8"), headers=headers
    )
    with urlopen(req, timeout=120) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body) if body else {}


def _execute_actions(
    base_url: str,
    token: str,
    session_id: str,
    actions: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    results = []
    for action in actions:
        action_type = action.get("type")
        if action_type == "note":
            results.append({"type": "note", "note": action.get("text")})
            continue
        if action_type == "tool":
            payload = {
                "command": action.get("command"),
                "timeout_sec": int(action.get("timeout_sec") or 120),
            }
            result = _post_json(base_url, token, session_id, "/tool", payload)
            results.append({"type": "tool", "payload": payload, "result": result})
            continue
        if action_type == "fs_read":
            payload = {
                "path": action.get("path"),
                "encoding": action.get("encoding") or "utf-8",
            }
            result = _post_json(base_url, token, session_id, "/fs/read", payload)
            results.append({"type": "fs_read", "payload": payload, "result": result})
            continue
        if action_type == "fs_write":
            payload = {
                "path": action.get("path"),
                "content": action.get("content") or "",
                "encoding": action.get("encoding") or "utf-8",
                "overwrite": bool(action.get("overwrite", True)),
            }
            result = _post_json(base_url, token, session_id, "/fs/write", payload)
            results.append({"type": "fs_write", "payload": payload, "result": result})
            continue
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Merlin autopilot planner/runner")
    parser.add_argument(
        "--events-dir", action="append", default=[], help="Event log directory or file"
    )
    parser.add_argument("--goal", default=None, help="Goal for Merlin to accomplish")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--token", default=DEFAULT_TOKEN)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--session-id", default=None)
    parser.add_argument("--max-events", type=int, default=50)
    parser.add_argument("--max-actions", type=int, default=6)
    parser.add_argument("--plan-out", default=None, help="Write plan JSON to file")
    parser.add_argument(
        "--plan-file", default=None, help="Load plan JSON from file (skip model)"
    )
    parser.add_argument("--approve", action="store_true", help="Execute plan actions")
    parser.add_argument(
        "--results-out", default=None, help="Write execution results to file"
    )
    args = parser.parse_args()

    session_id = args.session_id or uuid.uuid4().hex
    if not args.events_dir:
        default_path = Path("artifacts/merlin/datasets/merlin_events.jsonl")
        if default_path.exists():
            args.events_dir = [str(default_path)]

    events = _load_events(args.events_dir, None)
    if not events:
        print("No MerlinSessionEvent entries found.")
        return

    plan: Dict[str, Any]
    if args.plan_file:
        plan = json.loads(Path(args.plan_file).read_text(encoding="utf-8"))
    else:
        if not args.goal:
            raise SystemExit("--goal is required when no --plan-file is provided")
        summary = _summarize_events(events, args.max_events, 400)
        messages = _build_prompt(args.goal, summary, args.max_actions)
        payload = {
            "messages": messages,
            "temperature": 0.2,
        }
        if args.model:
            payload["model"] = args.model
        response = _openai_chat(args.base_url, args.token, session_id, payload)
        content = ""
        if isinstance(response, dict):
            choices = response.get("choices") or []
            if choices:
                content = (choices[0].get("message") or {}).get("content") or ""
        plan = _extract_json(content)

    actions = _validate_plan(plan, args.max_actions)
    output_plan = {
        "session_id": session_id,
        "actions": actions,
        "rationale": plan.get("rationale"),
        "warnings": plan.get("warnings", []),
    }

    if args.plan_out:
        Path(args.plan_out).write_text(
            json.dumps(output_plan, indent=2, ensure_ascii=True),
            encoding="utf-8",
        )

    print(json.dumps(output_plan, indent=2, ensure_ascii=True))

    if not args.approve:
        print("\nPlan generated. Re-run with --approve to execute.")
        return

    results = _execute_actions(args.base_url, args.token, session_id, actions)
    if args.results_out:
        Path(args.results_out).write_text(
            json.dumps(results, indent=2, ensure_ascii=True),
            encoding="utf-8",
        )
    else:
        print(json.dumps(results, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
