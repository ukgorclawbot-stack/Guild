#!/usr/bin/env python3
"""Run deterministic cross-host replay loops for orchestration evidence."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT_FOR_IMPORTS = Path(__file__).resolve().parents[2]
if str(REPO_ROOT_FOR_IMPORTS) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_FOR_IMPORTS))

from core.adapter_base import (
    AdapterCapabilities,
    AdapterState,
    CommandIntent,
    CommandTransport,
    GameAdapter,
    GameState,
    IntelligentCommandUsurper,
)

DEFAULT_JSON_OUT = Path("artifacts/diagnostics/cross_host_replay_harness_status.json")
DEFAULT_HOST_PROFILES = [
    ("desktop.ide", "desktop-ide-1"),
    ("android.device", "android-device-1"),
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return root / path


def _parse_host_profile(value: str) -> tuple[str, str]:
    if ":" not in value:
        raise argparse.ArgumentTypeError(
            f"invalid host profile '{value}'; expected '<host_class>:<host_id>'"
        )
    host_class, host_id = value.split(":", 1)
    host_class = host_class.strip()
    host_id = host_id.strip()
    if not host_class or not host_id:
        raise argparse.ArgumentTypeError(
            f"invalid host profile '{value}'; host_class and host_id are required"
        )
    return host_class, host_id


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run deterministic latch/sense/influence/release replay loops across host profiles."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Harness status output path (default: {DEFAULT_JSON_OUT}).",
    )
    parser.add_argument(
        "--host-profile",
        action="append",
        type=_parse_host_profile,
        help=(
            "Host profile as '<host_class>:<host_id>'. Repeat for multiple hosts. "
            "Defaults to desktop.ide + android.device."
        ),
    )
    return parser.parse_args()


class _HarnessAdapter(GameAdapter):
    def __init__(self) -> None:
        super().__init__("CrossHostReplayHarness", {})
        self._connected = False

    def _get_capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            has_window_detection=False,
            has_state_reading=True,
            has_input_injection=True,
            has_screenshot=False,
            has_grpc_bridge=False,
            has_memory_reading=False,
            supports_async=True,
            max_actions_per_second=200,
        )

    async def connect(self) -> bool:
        self._connected = True
        self.state = AdapterState.CONNECTED
        return True

    async def disconnect(self) -> bool:
        self._connected = False
        self.state = AdapterState.DISCONNECTED
        return True

    async def is_connected(self) -> bool:
        return self._connected

    async def find_window(self) -> bool:
        return self._connected

    async def capture_screenshot(self, region=None) -> bytes | None:  # type: ignore[override]
        return None

    async def click(
        self, x: int, y: int, button: str = "left", duration: float = 0.1
    ) -> bool:
        del x, y, button, duration
        return True

    async def move_mouse(self, x: int, y: int, duration: float = 0.5) -> bool:
        del x, y, duration
        return True

    async def send_key(self, key: str, modifiers=None) -> bool:  # type: ignore[override]
        del key, modifiers
        return True

    async def send_text(self, text: str, delay: float = 0.05) -> bool:
        del text, delay
        return True

    async def get_state(self, force_refresh: bool = False) -> GameState:
        del force_refresh
        return GameState(window_title="CrossHostReplayHarness")


@dataclass
class _HostRuntimeState:
    attached: bool = False
    phase: str = "idle"
    action_count: int = 0
    last_influence: str = ""


class ReplayHarnessTransport(CommandTransport):
    name = "replay_harness"
    priority = 1

    _LATCH = {"host.latch", "app.latch", "uia.latch"}
    _SENSE = {"host.sense", "app.sense", "uia.sense"}
    _INFLUENCE = {"ui.send_text", "app.send_text", "send_text"}
    _RELEASE = {"host.release", "app.release", "uia.release"}

    def __init__(self) -> None:
        self._states: dict[str, _HostRuntimeState] = {}

    def supports(self, intent: CommandIntent, adapter: GameAdapter) -> bool:
        del adapter
        command = intent.command.strip().lower()
        return (
            command in self._LATCH
            or command in self._SENSE
            or command in self._INFLUENCE
            or command in self._RELEASE
        )

    def _state_for(self, host_id: str) -> _HostRuntimeState:
        return self._states.setdefault(host_id, _HostRuntimeState())

    async def execute(self, intent: CommandIntent, adapter: GameAdapter) -> dict[str, Any]:
        del adapter
        command = intent.command.strip().lower()
        args = dict(intent.args or {})
        host_id = str(args.get("host_id") or "default")
        host_class = str(args.get("host_class") or "")
        state = self._state_for(host_id)

        if command in self._LATCH:
            state.attached = True
            state.phase = "latched"
            return {
                "ok": True,
                "host_id": host_id,
                "host_class": host_class,
                "phase": state.phase,
            }

        if command in self._SENSE:
            return {
                "ok": True,
                "host_id": host_id,
                "host_class": host_class,
                "snapshot": {
                    "attached": state.attached,
                    "phase": state.phase,
                    "action_count": state.action_count,
                    "last_influence": state.last_influence,
                },
            }

        if command in self._INFLUENCE:
            if not state.attached:
                return {"ok": False, "error": "not_latched", "host_id": host_id}
            text = str(args.get("text") or "")
            state.action_count += 1
            state.last_influence = text
            state.phase = "influenced"
            return {
                "ok": True,
                "host_id": host_id,
                "host_class": host_class,
                "phase": state.phase,
                "applied_text": text,
            }

        if command in self._RELEASE:
            if not state.attached:
                return {"ok": False, "error": "not_latched", "host_id": host_id}
            state.attached = False
            state.phase = "released"
            return {
                "ok": True,
                "host_id": host_id,
                "host_class": host_class,
                "phase": state.phase,
            }

        return {"ok": False, "error": f"unsupported:{intent.command}"}


def _result_phase(payload: dict[str, Any]) -> str | None:
    if "phase" in payload:
        return str(payload.get("phase"))
    snapshot = payload.get("snapshot")
    if isinstance(snapshot, dict) and "phase" in snapshot:
        return str(snapshot.get("phase"))
    return None


async def _run_harness(profiles: list[tuple[str, str]]) -> dict[str, Any]:
    adapter = _HarnessAdapter()
    transport = ReplayHarnessTransport()
    usurper = IntelligentCommandUsurper(adapter, transports=[transport])

    events: list[dict[str, Any]] = []
    host_results: list[dict[str, Any]] = []
    failures: list[str] = []

    await adapter.connect()
    try:
        for host_class, host_id in profiles:
            influence_text = f"influence:{host_id}"
            steps = [
                ("latch", "host.latch", {"host_id": host_id, "host_class": host_class}),
                ("sense_before", "host.sense", {"host_id": host_id, "host_class": host_class}),
                (
                    "influence",
                    "ui.send_text",
                    {
                        "host_id": host_id,
                        "host_class": host_class,
                        "text": influence_text,
                    },
                ),
                ("sense_after", "host.sense", {"host_id": host_id, "host_class": host_class}),
                ("release", "host.release", {"host_id": host_id, "host_class": host_class}),
            ]

            step_payloads: dict[str, dict[str, Any]] = {}
            host_ok = True
            for step_name, command, args in steps:
                payload = await usurper.execute(
                    CommandIntent(
                        command=command,
                        args=args,
                        preferred_transport="replay_harness",
                    )
                )
                step_payloads[step_name] = payload
                ok = bool(payload.get("ok"))
                if not ok:
                    host_ok = False
                    failures.append(f"{host_id}:{step_name}:{payload.get('error', 'failed')}")
                events.append(
                    {
                        "hostClass": host_class,
                        "hostId": host_id,
                        "step": step_name,
                        "command": command,
                        "ok": ok,
                        "phase": _result_phase(payload),
                        "transport": payload.get("transport"),
                    }
                )

            before = (step_payloads.get("sense_before") or {}).get("snapshot", {})
            after = (step_payloads.get("sense_after") or {}).get("snapshot", {})
            if not isinstance(before, dict):
                before = {}
            if not isinstance(after, dict):
                after = {}

            deterministic_assertions = {
                "beforeActionCountZero": int(before.get("action_count", -1)) == 0,
                "afterActionCountOne": int(after.get("action_count", -1)) == 1,
                "afterInfluenceMatches": str(after.get("last_influence") or "") == influence_text,
                "releasePhase": str((step_payloads.get("release") or {}).get("phase") or "")
                == "released",
            }
            for name, assertion_ok in deterministic_assertions.items():
                if not assertion_ok:
                    host_ok = False
                    failures.append(f"{host_id}:{name}:assertion_failed")

            host_results.append(
                {
                    "hostClass": host_class,
                    "hostId": host_id,
                    "ok": host_ok,
                    "assertions": deterministic_assertions,
                }
            )
    finally:
        await adapter.disconnect()

    canonical = [
        {
            "hostClass": e["hostClass"],
            "hostId": e["hostId"],
            "step": e["step"],
            "command": e["command"],
            "ok": e["ok"],
            "phase": e["phase"],
            "transport": e["transport"],
        }
        for e in events
    ]
    signature_source = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    deterministic_signature = hashlib.sha256(signature_source.encode("utf-8")).hexdigest()

    return {
        "hostProfiles": [
            {"hostClass": host_class, "hostId": host_id}
            for host_class, host_id in profiles
        ],
        "events": events,
        "hostResults": host_results,
        "summary": {
            "hostCount": len(profiles),
            "eventCount": len(events),
            "failureCount": len(failures),
        },
        "failures": failures,
        "deterministicSignature": deterministic_signature,
        "ok": len(failures) == 0 and all(bool(r.get("ok")) for r in host_results),
    }


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    out_path = _resolve(root, args.json_out)
    profiles = args.host_profile or list(DEFAULT_HOST_PROFILES)

    started = time.time()
    result = asyncio.run(_run_harness(profiles))
    payload: dict[str, Any] = {
        "schemaName": "CrossHostReplayHarnessStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "durationSeconds": round(time.time() - started, 6),
        **result,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("cross-host-replay-harness")
    print(f"hosts: {result['summary']['hostCount']}")
    print(f"events: {result['summary']['eventCount']}")
    print(f"failures: {result['summary']['failureCount']}")
    print(f"signature: {result['deterministicSignature']}")
    print(f"status: {'ok' if result['ok'] else 'failed'}")
    print(f"wrote: {out_path}")
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
