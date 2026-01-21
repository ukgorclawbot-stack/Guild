import asyncio
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from plugins.maelstrom.grpc_client import MaelstromClient


async def main() -> int:
    address = os.getenv("MAELSTROM_GRPC_ADDRESS") or "localhost:50052"
    client = await MaelstromClient.connect(address)
    if not client.is_connected:
        print("Maelstrom gRPC not reachable")
        return 1

    config = await client.get_config("resolution")
    if not config:
        print("Maelstrom gRPC responded without config")
        await client.close()
        return 1

    print(f"Maelstrom gRPC OK: resolution={config}")
    await client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
