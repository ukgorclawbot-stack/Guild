"""
Preset bundle quick examples.

Run with: python scripts/preset_examples.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.presets import (
    batch_bundle,
    coordination_bundle,
    home_automation_bundle,
    knowledge_bundle,
    mcp_bundle,
    merlin_bundle,
    monitoring_bundle,
    remote_access_bundle,
    research_bundle,
)


def main():
    print("Preset bundle examples")

    # Monitoring
    mon_ctx = monitoring_bundle.create_context(service="aas-hub")
    monitoring_bundle.configure_event_bus(mon_ctx)
    print("Monitoring state:", monitoring_bundle.snapshot_monitoring_state())

    # MCP
    mcp_ctx = mcp_bundle.create_context()
    print("MCP ping:", mcp_bundle.ping(mcp_ctx))

    # Merlin
    merlin_ctx = merlin_bundle.create_context()
    print("Merlin health:", merlin_bundle.health(merlin_ctx))

    # Home Automation
    home_ctx = home_automation_bundle.create_context()
    print("Home health:", home_automation_bundle.get_health(home_ctx))

    # Knowledge
    know_ctx = knowledge_bundle.create_context()
    solutions = knowledge_bundle.find_solutions(know_ctx, "timeout")
    print("Knowledge solutions:", json.dumps(solutions, indent=2))

    # Coordination
    coord_ctx = coordination_bundle.create_context()
    agents = coordination_bundle.list_active_agents(coord_ctx)
    print("Active agents:", json.dumps(agents, indent=2))

    # Remote Access
    ra_ctx = remote_access_bundle.create_context()
    report = remote_access_bundle.audit(ra_ctx, save=False)
    print("Remote access audit keys:", list(report.keys()))

    # Research
    research_ctx = research_bundle.create_context()
    print("Research offline:", research_ctx.offline_mode)

    # Batch (requires real batch id to retrieve)
    batch_ctx = batch_bundle.create_context()
    print("Batch manager ready:", bool(batch_ctx.batch_manager))


if __name__ == "__main__":
    main()
