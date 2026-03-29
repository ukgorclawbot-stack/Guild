import time
import asyncio
import json
import psutil
from loguru import logger
from typing import Dict, Any, Optional

try:
    import win32gui
    import win32process

    WINDOWS_SUPPORTED = True
except ImportError:
    WINDOWS_SUPPORTED = False


class EnvironmentScanner:
    """
    Monitors the active foreground application and window context.
    Emits events to the AAS backend for the Mimicry Engine.
    """

    def __init__(self, ws_manager=None):
        self.ws_manager = ws_manager
        self.last_app = None
        self.last_title = None
        self._running = False

    def get_active_window_info(self) -> Optional[Dict[str, Any]]:
        if not WINDOWS_SUPPORTED:
            return None

        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return None

            title = win32gui.GetWindowText(hwnd)
            _, pid = win32process.GetWindowThreadProcessId(hwnd)

            try:
                process = psutil.Process(pid)
                exe = process.name()
                # Common mapping for Mimicry Engine
                app_id = exe.lower().replace(".exe", "")
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                app_id = "unknown"
                exe = "unknown"

            return {
                "hwnd": hwnd,
                "title": title,
                "pid": pid,
                "exe": exe,
                "app_id": app_id,
            }
        except Exception as e:
            logger.debug(f"Failed to get active window: {e}")
            return None

    async def scan_loop(self, interval: float = 1.0):
        self._running = True
        logger.info("Environment Scanner started (Shape Shifter / Mimicry Engine)")

        while self._running:
            info = self.get_active_window_info()
            if info:
                app_id = info["app_id"]
                title = info["title"]

                # Only emit if the focus changed significantly
                if app_id != self.last_app or title != self.last_title:
                    self.last_app = app_id
                    self.last_title = title

                    event = {
                        "event_type": "mimicry_context_update",
                        "payload": {
                            "app_id": app_id,
                            "window_title": title,
                            "exe": info["exe"],
                            "timestamp": time.time(),
                        },
                    }

                    logger.debug(f"Mimicry Context: {app_id} - {title}")

                    if self.ws_manager:
                        await self.ws_manager.broadcast(event)

            await asyncio.sleep(interval)

    def stop(self):
        self._running = False


if __name__ == "__main__":
    # Test execution
    async def test():
        scanner = EnvironmentScanner()
        await scanner.scan_loop(interval=0.5)

    try:
        asyncio.run(test())
    except KeyboardInterrupt:
        pass
