import asyncio
import json
import os
import sys

import websockets


def _resolve_ws_url() -> str:
    env_url = os.getenv("AAS_WS_URL")
    if env_url:
        return env_url
    host = os.getenv("AAS_WEB_HOST", "localhost")
    if host in {"0.0.0.0", "::"}:
        host = "127.0.0.1"
    port = os.getenv("AAS_WEB_PORT", "8000")
    return f"ws://{host}:{port}/ws/events"


async def listen():
    uri = _resolve_ws_url()
    print(f"Connecting to {uri}...")
    try:
        async with websockets.connect(uri) as websocket:
            print("Connected! Waiting for events...")
            while True:
                message = await websocket.recv()
                data = json.loads(message)
                print(f"\n🔔 [EVENT] {data.get('event_type')}")
                print(f"   Task: {data.get('task_id')} - {data.get('title')}")
                print(
                    f"   Status: {data.get('status')} | Assignee: {data.get('assignee')}"
                )
                print(f"   Time: {data.get('timestamp')}")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    try:
        asyncio.run(listen())
    except KeyboardInterrupt:
        print("\nStopped.")
