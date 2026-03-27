#!/usr/bin/env python3
"""Run a safe local host-control probe and refresh transport diagnostics."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT_FOR_IMPORTS = Path(__file__).resolve().parents[2]
if str(REPO_ROOT_FOR_IMPORTS) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_FOR_IMPORTS))

from core.adapter_base import (
    AdapterCapabilities,
    AdapterState,
    GameAdapter,
    GameState,
    IntelligentCommandUsurper,
)

DEFAULT_DIAGNOSTICS_OUT = Path("artifacts/diagnostics/usurper_transport_diagnostics.json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run a safe local transport probe to build fresh usurper diagnostics."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--diagnostics-out",
        type=Path,
        default=DEFAULT_DIAGNOSTICS_OUT,
        help=f"Diagnostics output path (default: {DEFAULT_DIAGNOSTICS_OUT}).",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=5,
        help="Probe loop iterations (default: 5).",
    )
    parser.add_argument(
        "--preserve-existing",
        action="store_true",
        help="Preserve existing transport entries not updated by this probe.",
    )
    return parser.parse_args()


def _resolve(root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return root / path


def _load_json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _extract_diagnostics(raw: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    candidate = raw.get("diagnostics")
    if isinstance(candidate, dict):
        return {
            str(name): dict(entry)
            for name, entry in candidate.items()
            if isinstance(entry, dict)
        }
    return {str(name): dict(entry) for name, entry in raw.items() if isinstance(entry, dict)}


class _ProbeAdapter(GameAdapter):
    def __init__(self) -> None:
        super().__init__("HostControlProbe", {})
        self._connected = False
        self._stats = {
            "clicks": 0,
            "moves": 0,
            "keys": 0,
            "texts": 0,
            "states": 0,
        }

    def _get_capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            has_window_detection=True,
            has_state_reading=True,
            has_input_injection=True,
            has_screenshot=False,
            has_grpc_bridge=False,
            has_memory_reading=False,
            supports_async=True,
            max_actions_per_second=250,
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
        self._stats["clicks"] += 1
        return True

    async def move_mouse(self, x: int, y: int, duration: float = 0.5) -> bool:
        del x, y, duration
        self._stats["moves"] += 1
        return True

    async def send_key(self, key: str, modifiers=None) -> bool:  # type: ignore[override]
        del key, modifiers
        self._stats["keys"] += 1
        return True

    async def send_text(self, text: str, delay: float = 0.05) -> bool:
        del text, delay
        self._stats["texts"] += 1
        return True

    async def get_state(self, force_refresh: bool = False) -> GameState:
        del force_refresh
        self._stats["states"] += 1
        return GameState(
            window_title="HostControlProbe",
            raw_data=dict(self._stats),
        )


async def _run_probe(iterations: int) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    adapter = _ProbeAdapter()
    usurper = IntelligentCommandUsurper(adapter)

    commands: list[tuple[str, dict[str, Any]]] = [
        ("ui.click", {"x": 10, "y": 12, "button": "left"}),
        ("ui.move_mouse", {"x": 14, "y": 16, "duration": 0.01}),
        ("ui.send_key", {"key": "a"}),
        ("ui.send_text", {"text": "probe"}),
        ("ui.get_state", {"force_refresh": True}),
    ]

    expected_attempts = iterations * len(commands)
    failures = 0
    executed = 0
    await adapter.connect()
    try:
        for _ in range(iterations):
            for command, args in commands:
                payload = await usurper.execute(command, args)
                executed += 1
                if not bool(payload.get("ok")):
                    failures += 1
    finally:
        await adapter.disconnect()

    diagnostics = usurper.get_transport_diagnostics()
    report = {
        "iterations": iterations,
        "commandsPerIteration": len(commands),
        "expectedAttempts": expected_attempts,
        "executedAttempts": executed,
        "failures": failures,
    }
    return diagnostics, report


def main() -> int:
    args = parse_args()
    iterations = max(1, int(args.iterations))
    root = args.repo_root.resolve()
    diagnostics_out = _resolve(root, args.diagnostics_out)

    diagnostics, report = asyncio.run(_run_probe(iterations))

    merged_diagnostics = dict(diagnostics)
    if args.preserve_existing and diagnostics_out.exists():
        previous_raw = _load_json(diagnostics_out)
        previous = _extract_diagnostics(previous_raw)
        previous.update(merged_diagnostics)
        merged_diagnostics = previous

    generated_at = time.time()
    payload = {
        "generated_at": generated_at,
        "source": "host_control_transport_probe",
        "probe": report,
        "diagnostics": merged_diagnostics,
    }
    diagnostics_out.parent.mkdir(parents=True, exist_ok=True)
    diagnostics_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    adapter_input = merged_diagnostics.get("adapter_input", {})
    attempts = int(float(adapter_input.get("attempts", 0)))
    success_rate = adapter_input.get("success_rate")

    print("host-control-transport-probe")
    print(f"iterations: {iterations}")
    print(f"executed_attempts: {report['executedAttempts']}")
    print(f"failures: {report['failures']}")
    print(f"adapter_input_attempts: {attempts}")
    print(f"adapter_input_success_rate: {success_rate}")
    print(f"transports: {len(merged_diagnostics)}")
    print(f"wrote: {diagnostics_out}")

    return 0 if report["failures"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
