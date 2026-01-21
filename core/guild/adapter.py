from typing import Any, Optional

from loguru import logger


class Wizard101Adapter:
    """
    Adapter for interacting with Wizard101 via gRPC/IPC.
    """

    def __init__(self, grpc_stub: Optional[Any] = None) -> None:
        self.stub = grpc_stub

    async def find_window(self) -> bool:
        logger.info("Wizard101Adapter: Finding game window...")
        return True

    async def click(self, x: int, y: int) -> bool:
        logger.info(f"Wizard101Adapter: Clicking at ({x}, {y})")
        if self.stub:
            # Mock or real gRPC call
            pass
        return True

    async def send_key(self, key: str) -> bool:
        logger.info(f"Wizard101Adapter: Sending key '{key}'")
        return True

    async def get_state(self) -> dict[str, str]:
        logger.info("Wizard101Adapter: Getting game state...")
        return {"status": "running", "location": "unknown"}
