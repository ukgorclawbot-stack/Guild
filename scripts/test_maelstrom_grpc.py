import asyncio
import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from plugins.maelstrom.grpc_client import MaelstromClient


async def main() -> None:
    address = os.getenv("MAELSTROM_GRPC_ADDRESS") or "localhost:50052"
    print(f"Connecting to Maelstrom gRPC at {address}...")
    client = await MaelstromClient.connect(address)
    if not client.is_connected:
        print("Failed to connect.")
        return

    print("Enable plugin: SampleOverlay")
    enable = await client.execute_command("enable_plugin", {"plugin": "SampleOverlay"})
    print(enable)

    print("Disable plugin: SampleOverlay")
    disable = await client.execute_command(
        "disable_plugin", {"plugin": "SampleOverlay"}
    )
    print(disable)

    print("Get config")
    config = await client.get_config("resolution")
    print({"resolution": config})

    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
