import asyncio
import tempfile
from pathlib import Path
from loguru import logger
import sys

# Enable debug logging
logger.remove()
logger.add(sys.stderr, level="DEBUG")

from core.agent_gateway import AgentGateway

class MockHub:
    class MockCollab:
        def check_in(self, *a, **k):
            return "sess"
        def heartbeat(self, *a):
            pass
    
    class MockEvents:
        def emit(self, *a, **k):
            pass
    
    def __init__(self):
        self.collaboration = self.MockCollab()
        self.events = self.MockEvents()
        self.plugin_runtime = None

class MockConfig:
    agent_gateway_enabled = True
    agent_http_enabled = False
    agent_ws_enabled = False
    agent_file_enabled = False
    agent_git_enabled = False
    agent_bus_enabled = False
    agent_plugin_enabled = False

async def test():
    hub = MockHub()
    config = MockConfig()
    gw = AgentGateway(hub, config)
    gw._outbox_root = Path(tempfile.mkdtemp()) / '.aas' / 'reliability'
    
    print(f"Outbox root: {gw._outbox_root}")
    print(f"Config.agent_gateway_enabled: {config.agent_gateway_enabled}")
    print(f"Before initialize - Outbox: {gw.outbox}, Initialized: {gw._outbox_initialized}")
    
    # Call get_outbox directly to see the error
    try:
        from kernel.reliability import get_outbox
        outbox = await get_outbox(outbox_root=gw._outbox_root)
        print(f"get_outbox returned: {outbox}")
        gw.outbox = outbox
    except Exception as e:
        print(f"Exception from get_outbox: {e}")
        import traceback
        traceback.print_exc()
    
    if gw.outbox:
        health = await gw.outbox.health_check()
        print(f"Health: {health}")
    else:
        print("Outbox is None!")
    
    await gw.shutdown()

asyncio.run(test())
