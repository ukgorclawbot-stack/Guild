"""Parallel agent runner for local agent + LM Studio + OpenCode workflows.

Supports:
- Single-host (multiple logical agents on one local agent host)
- Multi-host (agents pinned to different local agent hosts)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_TIMEOUT_SEC = 120


@dataclass
class HostConfig:
    host_id: str
    base_url: str
    token: Optional[str] = None
    max_concurrency: int = 4


@dataclass
class AgentConfig:
    agent_id: str
    kind: str
    host_id: str
    model: Optional[str] = None
    settings: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskResult:
    task_id: str
    ok: bool
    status_code: int
    elapsed_ms: float
    output: Any
    error: Optional[str] = None


def _load_json(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Config must be a JSON object")
    return data


def _normalize_hosts(config: Dict[str, Any]) -> Dict[str, HostConfig]:
    hosts: Dict[str, HostConfig] = {}
    if "hosts" in config:
        for entry in config["hosts"]:
            host_id = entry.get("id") or entry.get("host_id")
            if not host_id:
                raise ValueError("Each host entry needs an id")
            hosts[host_id] = HostConfig(
                host_id=host_id,
                base_url=entry["base_url"],
                token=entry.get("token"),
                max_concurrency=int(entry.get("max_concurrency", 4)),
            )
        return hosts

    host_entry = config.get("host") or {}
    base_url = host_entry.get("base_url") or config.get("base_url")
    if not base_url:
        raise ValueError("Config needs host.base_url or hosts[].base_url")
    host_id = host_entry.get("id") or "default"
    hosts[host_id] = HostConfig(
        host_id=host_id,
        base_url=base_url,
        token=host_entry.get("token") or config.get("token"),
        max_concurrency=int(host_entry.get("max_concurrency", 4)),
    )
    return hosts


def _normalize_agents(
    config: Dict[str, Any], hosts: Dict[str, HostConfig]
) -> Dict[str, AgentConfig]:
    agents: Dict[str, AgentConfig] = {}
    for entry in config.get("agents", []):
        agent_id = entry.get("id") or entry.get("agent_id")
        if not agent_id:
            raise ValueError("Each agent entry needs an id")
        host_id = entry.get("host") or entry.get("host_id") or next(iter(hosts.keys()))
        if host_id not in hosts:
            raise ValueError(f"Unknown host id for agent {agent_id}: {host_id}")
        agents[agent_id] = AgentConfig(
            agent_id=agent_id,
            kind=entry.get("kind", "tool"),
            host_id=host_id,
            model=entry.get("model"),
            settings=entry.get("settings", {}),
        )
    return agents


def _prepare_payload(
    task: Dict[str, Any], agent: Optional[AgentConfig]
) -> Dict[str, Any]:
    task_type = task.get("type")
    payload = dict(task.get("payload") or {})

    if task_type == "chat":
        if "message" in task:
            payload.setdefault("message", task["message"])
        if "system" in task:
            payload.setdefault("system", task["system"])
        if agent and agent.model:
            payload.setdefault("model", agent.model)
        if task.get("stream"):
            payload["stream"] = True
        return payload

    if task_type in {"openai_responses", "openai_chat", "anthropic_messages"}:
        if agent and agent.model:
            payload.setdefault("model", agent.model)
        return payload

    if task_type == "proxy":
        if agent and agent.model and "json" in payload:
            payload["json"].setdefault("model", agent.model)
        return payload

    if task_type == "tool":
        payload.setdefault("command", task.get("command"))
        payload.setdefault(
            "timeout_sec", int(task.get("timeout_sec", DEFAULT_TIMEOUT_SEC))
        )
        return payload

    if task_type == "opencode":
        if "command" in task:
            payload["command"] = task["command"]
        else:
            contract = task.get("contract_path") or task.get("contract")
            if not contract:
                raise ValueError("opencode task requires contract_path or command")
            log_file = task.get("log_file") or f"opencode_{task.get('id', 'task')}.log"
            payload["command"] = (
                f'python tools/opencode_adapter/opencode_adapter.py "{contract}" --retry --log "{log_file}"'
            )
        payload.setdefault(
            "timeout_sec", int(task.get("timeout_sec", DEFAULT_TIMEOUT_SEC))
        )
        return payload

    if task_type.startswith("fs_"):
        return payload

    if task_type == "plugin":
        payload.setdefault("command", task.get("command"))
        payload.setdefault(
            "timeout_sec", int(task.get("timeout_sec", DEFAULT_TIMEOUT_SEC))
        )
        return payload

    raise ValueError(f"Unknown task type: {task_type}")


def _endpoint_for_task(task_type: str) -> str:
    mapping = {
        "tool": "/tool",
        "opencode": "/tool",
        "plugin": "/tool",
        "chat": "/chat",
        "openai_responses": "/lmstudio/openai/responses",
        "openai_chat": "/lmstudio/openai/chat-completions",
        "anthropic_messages": "/lmstudio/anthropic/messages",
        "proxy": "/lmstudio/proxy",
        "fs_read": "/fs/read",
        "fs_write": "/fs/write",
        "fs_list": "/fs/list",
        "fs_stat": "/fs/stat",
        "fs_delete": "/fs/delete",
        "fs_mkdir": "/fs/mkdir",
    }
    if task_type not in mapping:
        raise ValueError(f"Unsupported task type: {task_type}")
    return mapping[task_type]


def _request_json(
    method: str, url: str, token: Optional[str], payload: Optional[Dict[str, Any]]
) -> tuple[int, Any]:
    headers = {}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=DEFAULT_TIMEOUT_SEC) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, _try_json(raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        return exc.code, _try_json(raw)
    except Exception as exc:  # noqa: BLE001
        return 0, {"error": str(exc)}


def _try_json(raw: str) -> Any:
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"text": raw}


async def _run_task(
    task: Dict[str, Any],
    agent: Optional[AgentConfig],
    host: HostConfig,
    semaphore: asyncio.Semaphore,
) -> TaskResult:
    async with semaphore:
        start = time.perf_counter()
        try:
            payload = _prepare_payload(task, agent)
            endpoint = _endpoint_for_task(task["type"])
            url = host.base_url.rstrip("/") + endpoint
            status, output = await asyncio.to_thread(
                _request_json, "POST", url, host.token, payload
            )
            ok = status != 0 and status < 400
            return TaskResult(
                task_id=str(task.get("id") or task.get("task_id") or "task"),
                ok=ok,
                status_code=status,
                elapsed_ms=(time.perf_counter() - start) * 1000,
                output=output,
                error=None if ok else str(output),
            )
        except Exception as exc:  # noqa: BLE001
            return TaskResult(
                task_id=str(task.get("id") or task.get("task_id") or "task"),
                ok=False,
                status_code=0,
                elapsed_ms=(time.perf_counter() - start) * 1000,
                output={},
                error=str(exc),
            )


async def _run_all(config: Dict[str, Any]) -> Dict[str, Any]:
    hosts = _normalize_hosts(config)
    agents = _normalize_agents(config, hosts)
    tasks = config.get("tasks", [])

    semaphores = {
        host_id: asyncio.Semaphore(host.max_concurrency)
        for host_id, host in hosts.items()
    }
    results: list[TaskResult] = []

    async def _resolve_and_run(task: Dict[str, Any]) -> None:
        agent_id = task.get("agent") or task.get("agent_id")
        agent = agents.get(agent_id) if agent_id else None
        host_id = task.get("host") or (
            agent.host_id if agent else next(iter(hosts.keys()))
        )
        host = hosts[host_id]
        res = await _run_task(task, agent, host, semaphores[host_id])
        results.append(res)

    await asyncio.gather(*[_resolve_and_run(task) for task in tasks])

    payload = {
        "summary": {
            "total": len(results),
            "ok": sum(1 for r in results if r.ok),
            "failed": sum(1 for r in results if not r.ok),
        },
        "results": [r.__dict__ for r in results],
    }
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Parallel agent runner")
    parser.add_argument("--config", required=True, help="Path to config JSON")
    parser.add_argument("--output", default=None, help="Optional output JSON path")
    args = parser.parse_args()

    config_path = Path(args.config)
    config = _load_json(config_path)

    if "tasks" not in config:
        raise SystemExit("Config must include a tasks list")

    result = asyncio.run(_run_all(config))
    print(json.dumps(result, indent=2))

    output_path = args.output or config.get("output_path")
    if output_path:
        Path(output_path).write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
