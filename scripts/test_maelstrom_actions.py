import asyncio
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
        print("Maelstrom gRPC not reachable.")
        return

    snapshot = await client.get_snapshot_once()
    print(f"Snapshot: {snapshot}")

    print("Get state")
    state = await client.execute_command("get_state", {})
    print(state)

    print("Get position")
    position = await client.execute_command("get_position", {})
    print(position)

    print("Click (100, 100)")
    click = await client.execute_command("click", {"x": 100, "y": 100})
    print(click)

    print("Template click (passbutton)")
    template_click = await client.execute_command(
        "click", {"template": "passbutton", "threshold": 0.8}
    )
    print(template_click)

    print("Open menu (ESC)")
    open_menu = await client.execute_command("open_menu", {"menu": "ESC"})
    print(open_menu)

    print("Cast spell (sample)")
    cast_spell = await client.execute_command("cast_spell", {"spell": "sample_spell"})
    print(cast_spell)

    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
