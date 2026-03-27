#!/usr/bin/env python3
"""
Phase 5A: Swarm Heartbeat Emitter

This script emits periodic heartbeats to the swarm membership system.
Designed to run as a scheduled task for continuous swarm member registration.

Usage:
  python scripts/swarm_heartbeat_emitter.py [--interval 30] [--ttl 60]
"""

import argparse
import asyncio
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

# Setup paths
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from loguru import logger


def _get_node_id() -> str:
    """Get or create stable node identity."""
    node_id_file = REPO_ROOT / ".opencode" / "node_id.txt"

    if node_id_file.exists():
        return node_id_file.read_text().strip()

    # Create stable node ID based on hostname and user
    import socket
    import getpass

    node_id = f"{socket.gethostname()}-{getpass.getuser()}"

    node_id_file.parent.mkdir(parents=True, exist_ok=True)
    node_id_file.write_text(node_id)
    return node_id


def _get_instance_id() -> str:
    """Get or create instance identity."""
    instance_id_file = REPO_ROOT / ".opencode" / "instance_id.txt"

    if instance_id_file.exists():
        instance_id = instance_id_file.read_text().strip()
        # Rotate instance ID on each run (represents process restart)
        new_instance_id = str(uuid.uuid4())[:8]
        instance_id_file.write_text(new_instance_id)
        return new_instance_id

    # Create initial instance ID
    instance_id = str(uuid.uuid4())[:8]
    instance_id_file.parent.mkdir(parents=True, exist_ok=True)
    instance_id_file.write_text(instance_id)
    return instance_id


def _get_capabilities() -> list:
    """Discover available capabilities from plugin system."""
    return [
        "orchestration@5.0.0",
        "routing@3.0.0",
        "discovery@1.0.0",
        "coordination@5.0.0",
    ]


def _create_heartbeat(
    node_id: str,
    instance_id: str,
    ttl_sec: int = 60,
) -> Dict[str, Any]:
    """Create a swarm membership heartbeat."""
    now = datetime.now(timezone.utc)

    heartbeat = {
        "schemaName": "SwarmMembershipHeartbeat",
        "schemaVersion": "1.0.0",
        "nodeId": node_id,
        "instanceId": instance_id,
        "emittedUtc": now.isoformat(),
        "ttlSec": ttl_sec,
        "health": {
            "status": "ok",
            "details": "Heartbeat emission task running normally",
        },
        "capabilities": _get_capabilities(),
        "weights": {
            "orchestration@5.0.0": 10,
            "routing@3.0.0": 8,
            "discovery@1.0.0": 5,
            "coordination@5.0.0": 10,
        },
        "labels": {
            "phase": "5a-swarm",
            "component": "heartbeat-emitter",
        },
    }

    return heartbeat


def _publish_heartbeat(heartbeat: Dict[str, Any]) -> bool:
    """Publish heartbeat to NATS or local coordinator."""
    # Fallback: write to local heartbeat log
    heartbeat_log = (
        REPO_ROOT
        / ".opencode"
        / "runs"
        / "heartbeats"
        / f"{datetime.now().strftime('%Y%m%d')}.jsonl"
    )
    heartbeat_log.parent.mkdir(parents=True, exist_ok=True)

    with open(heartbeat_log, "a") as f:
        f.write(json.dumps(heartbeat) + "\n")

    logger.info(
        f"Published heartbeat locally: {heartbeat['nodeId']}/{heartbeat['instanceId']}"
    )
    return True


def main(argv: Optional[list] = None) -> int:
    """Main entry point."""
    if argv is None:
        argv = sys.argv[1:]

    parser = argparse.ArgumentParser(description="Phase 5A Swarm Heartbeat Emitter")
    parser.add_argument(
        "--interval", type=int, default=30, help="Heartbeat interval in seconds"
    )
    parser.add_argument("--ttl", type=int, default=60, help="Heartbeat TTL in seconds")
    parser.add_argument(
        "--count",
        type=int,
        default=1,
        help="Number of heartbeats to emit (1 for scheduled task)",
    )

    args = parser.parse_args(argv)

    # Setup logging
    logger.add(
        REPO_ROOT / ".opencode" / "runs" / "logs" / "heartbeat_emitter.log",
        rotation="1 day",
        retention="7 days",
        level="INFO",
    )

    logger.info("=" * 60)
    logger.info("Phase 5A: Swarm Heartbeat Emitter")
    logger.info("=" * 60)

    node_id = _get_node_id()
    instance_id = _get_instance_id()

    logger.info(f"Node ID: {node_id}")
    logger.info(f"Instance ID: {instance_id}")
    logger.info(f"Heartbeat TTL: {args.ttl}s")

    success_count = 0
    for i in range(args.count):
        try:
            heartbeat = _create_heartbeat(
                node_id=node_id,
                instance_id=instance_id,
                ttl_sec=args.ttl,
            )

            if _publish_heartbeat(heartbeat):
                success_count += 1

            if i < args.count - 1:
                logger.info(f"Waiting {args.interval}s before next heartbeat...")
                import time

                time.sleep(args.interval)

        except Exception as e:
            logger.error(f"Error emitting heartbeat: {e}", exc_info=True)

    logger.info(f"Heartbeat emission complete: {success_count}/{args.count} successful")

    if success_count > 0:
        logger.info("Phase 5A heartbeat emission succeeded")
        return 0
    else:
        logger.error("Phase 5A heartbeat emission failed")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
