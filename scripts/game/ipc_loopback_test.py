#!/usr/bin/env python3
"""Start a temporary IPC bridge and run the live IPC test against it."""

from __future__ import annotations

import asyncio
import contextlib
import socket
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.ipc_server import BridgeService, serve_ipc


def _find_free_port(start: int = 50051, attempts: int = 5) -> int:
    for offset in range(attempts):
        port = start + offset
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", port))
            return port
        except OSError:
            continue
        finally:
            sock.close()
    return start


async def _run_test(port: int) -> int:
    from scripts.game.ipc_live_test import main as live_main

    # Set environment for live test
    import os

    os.environ["AAS_IPC_PORT"] = str(port)
    return await live_main()


async def main() -> int:
    port = _find_free_port()
    service = BridgeService()
    server_task = asyncio.create_task(
        serve_ipc(port=port, service=service, ports=[port])
    )

    # Wait briefly for server startup
    for _ in range(50):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.2)
        try:
            sock.connect(("127.0.0.1", port))
            sock.close()
            break
        except Exception:
            await asyncio.sleep(0.1)
        finally:
            sock.close()

    result = await _run_test(port)

    server_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await server_task

    return result


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
