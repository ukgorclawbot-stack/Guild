#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from core.blackboard_orchestrator import Layer, TaskSpec
from core.managers import ManagerHub


def _parse_json(raw: str, label: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON for {label}: {exc}") from exc


def _parse_tasks(args: argparse.Namespace) -> List[TaskSpec]:
    if args.tasks_file:
        if not args.tasks_file.exists():
            raise ValueError(f"tasks file not found: {args.tasks_file}")
        raw = args.tasks_file.read_text(encoding="utf-8")
        payload = _parse_json(raw, "--tasks-file")
    elif args.tasks_json:
        payload = _parse_json(args.tasks_json, "--tasks-json")
    else:
        payload = []

    if payload in (None, ""):
        payload = []
    if not isinstance(payload, list):
        raise ValueError("tasks payload must be a JSON array")

    tasks: List[TaskSpec] = []
    for idx, item in enumerate(payload):
        if not isinstance(item, dict):
            raise ValueError(f"tasks[{idx}] must be an object")
        layer_raw = str(item.get("layer") or Layer.RESEARCH.value)
        try:
            layer = Layer(layer_raw)
        except ValueError as exc:
            raise ValueError(
                f"tasks[{idx}] has unsupported layer '{layer_raw}'"
            ) from exc

        task_payload = item.get("payload") or {}
        if not isinstance(task_payload, dict):
            task_payload = {"value": task_payload}

        tasks.append(
            TaskSpec(
                id=item.get("id") or f"T{idx + 1}",
                layer=layer,
                payload=task_payload,
                depends_on=[str(dep) for dep in (item.get("depends_on") or [])],
            )
        )
    return tasks


async def _run(args: argparse.Namespace) -> int:
    hub = ManagerHub.create()
    orchestrator = hub.blackboard_orchestrator
    tasks = _parse_tasks(args)
    if not tasks:
        tasks = [
            TaskSpec(
                id="T1",
                layer=Layer.RESEARCH,
                payload={"query": args.objective},
            )
        ]

    state = await orchestrator.run_async(
        objective=args.objective,
        tasks=tasks,
        session_id=args.session_id,
    )
    output = (
        state.to_dict()
        if args.verbose
        else {
            "session_id": state.session_id,
            "status": state.status,
            "current_layer": state.current_layer,
            "task_count": len(state.memory.tasks),
            "error_count": len(state.memory.error_trace),
        }
    )
    print(json.dumps(output, indent=2))
    return 0 if state.status == "complete" else 1


async def _resume(args: argparse.Namespace) -> int:
    hub = ManagerHub.create()
    orchestrator = hub.blackboard_orchestrator
    state = await orchestrator.resume_async(args.session_id)
    output = (
        state.to_dict()
        if args.verbose
        else {
            "session_id": state.session_id,
            "status": state.status,
            "current_layer": state.current_layer,
            "task_count": len(state.memory.tasks),
            "error_count": len(state.memory.error_trace),
        }
    )
    print(json.dumps(output, indent=2))
    return 0 if state.status == "complete" else 1


def _show(args: argparse.Namespace) -> int:
    hub = ManagerHub.create()
    orchestrator = hub.blackboard_orchestrator
    store = getattr(orchestrator, "session_store", None)
    if store is None:
        print('{"error": "session store is not configured"}')
        return 1
    data = store.load(args.session_id)
    if data is None:
        print(json.dumps({"error": "session not found", "session_id": args.session_id}))
        return 1
    if args.summary:
        memory = data.get("memory") or {}
        tasks = memory.get("tasks") or []
        errors = memory.get("error_trace") or []
        summary = {
            "session_id": data.get("session_id"),
            "status": data.get("status"),
            "current_layer": data.get("current_layer"),
            "task_count": len(tasks),
            "error_count": len(errors),
        }
        print(json.dumps(summary, indent=2))
        return 0
    print(json.dumps(data, indent=2))
    return 0


def _list_sessions(args: argparse.Namespace) -> int:
    hub = ManagerHub.create()
    orchestrator = hub.blackboard_orchestrator
    store = getattr(orchestrator, "session_store", None)
    if store is None:
        print('{"error": "session store is not configured"}')
        return 1
    list_recent = getattr(store, "list_recent", None)
    if not callable(list_recent):
        print('{"error": "session store does not support listing"}')
        return 1
    sessions = list_recent(limit=max(1, int(args.limit)))
    print(json.dumps({"sessions": sessions}, indent=2))
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Blackboard orchestrator CLI")
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Start a blackboard session")
    run_parser.add_argument("objective", help="Session objective")
    run_parser.add_argument(
        "--session-id",
        default="blackboard-cli-session",
        help="Session id (default: blackboard-cli-session)",
    )
    run_parser.add_argument(
        "--tasks-json",
        default=None,
        help="JSON array of task specs",
    )
    run_parser.add_argument(
        "--tasks-file",
        type=Path,
        default=None,
        help="Path to JSON file with task specs",
    )
    run_parser.add_argument("--verbose", action="store_true", help="Print full state")

    resume_parser = subparsers.add_parser("resume", help="Resume a saved session")
    resume_parser.add_argument("session_id", help="Session id")
    resume_parser.add_argument(
        "--verbose", action="store_true", help="Print full state"
    )

    show_parser = subparsers.add_parser("show", help="Show persisted session")
    show_parser.add_argument("session_id", help="Session id")
    show_parser.add_argument(
        "--summary",
        action="store_true",
        help="Print summary only",
    )

    list_parser = subparsers.add_parser("list", help="List recent persisted sessions")
    list_parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Maximum sessions to return (default: 20)",
    )

    return parser


def main(argv: List[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 1

    try:
        if args.command == "run":
            return asyncio.run(_run(args))
        if args.command == "resume":
            return asyncio.run(_resume(args))
        if args.command == "show":
            return _show(args)
        if args.command == "list":
            return _list_sessions(args)
        parser.print_help()
        return 1
    except Exception as exc:
        print(json.dumps({"error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
