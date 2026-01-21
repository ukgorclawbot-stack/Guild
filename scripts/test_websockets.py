import asyncio
import json
import os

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


async def test_ws():
    uri = _resolve_ws_url()
    try:
        async with websockets.connect(uri) as websocket:
            print(f"Connected to {uri}")

            # Wait for a broadcast message
            while True:
                message = await websocket.recv()
                data = json.loads(message)
                print(
                    f"Received event: {data['event_type']} for task {data['task_id']}"
                )
                if data["event_type"] == "COMPLETED" and data["task_id"] == "AAS-119":
                    print("Success: Received completion event!")
                    break
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    asyncio.run(test_ws())
