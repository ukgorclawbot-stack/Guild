#!/usr/bin/env python3
"""
Guild Delegator - Federation Handoff Script

This script delegates tasks from AaroneousAutomationSuite (AAS) to the
external Guild repository (Aarogaming/Guild) using the v1.0.0 Federation Contracts.

It satisfies two delivery mechanisms:
1. Local Artifacts (Option B): Writes a strict JSON payload compliant with
   `library/contracts/discovery/seed.schema.json` to `artifacts/handoff/`.
2. GitHub Issues (Option A): Uses the GitHub CLI (`gh`) to open an issue on
   the Guild repo, containing the standardized payload.

Usage:
    python scripts/delegate_to_guild.py --topic "Feature X" --query "Implement Y..."
"""

import os
import json
import uuid
import argparse
import subprocess
from datetime import datetime, timezone
from pathlib import Path

# Paths
REPO_ROOT = Path(__file__).resolve().parents[1]
HANDOFF_DIR = REPO_ROOT / "artifacts" / "handoff"
GUILD_REPO = "Aarogaming/Guild"


def generate_seed_payload(topic: str, query: str) -> dict:
    """Generate a payload conforming to seed.schema.json."""
    # Ensure seed_id conforms to pattern ^seed-[a-f0-9]{12,40}$
    seed_id = f"seed-{uuid.uuid4().hex.replace('-', '')}"

    return {
        "schema_version": 1,
        "seed_id": seed_id,
        "topic": topic,
        "query": query,
        "source": "local",
        "priority": 5,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def dispatch_to_github(payload: dict) -> bool:
    """Use `gh` CLI to create an issue on the Guild repository."""
    print(f"Dispatching task to {GUILD_REPO} via GitHub CLI...")

    title = f"Federation Task: {payload['topic']}"
    body = (
        "### AAS Federation Discovery Seed\n"
        f"**Topic:** {payload['topic']}\n\n"
        "**Query / Instructions:**\n"
        f"{payload['query']}\n\n"
        "---\n"
        "**Contract Payload (`seed.schema.json`):**\n"
        "```json\n"
        f"{json.dumps(payload, indent=2)}\n"
        "```\n"
    )

    try:
        # Check if gh is installed and authenticated
        subprocess.run(["gh", "auth", "status"], check=True, capture_output=True)

        # Create the issue
        result = subprocess.run(
            [
                "gh",
                "issue",
                "create",
                "--repo",
                GUILD_REPO,
                "--title",
                title,
                "--body",
                body,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        print(f"Successfully dispatched! Issue URL: {result.stdout.strip()}")
        return True
    except FileNotFoundError:
        print("Warning: GitHub CLI (`gh`) is not installed. Task saved locally only.")
        return False
    except subprocess.CalledProcessError as e:
        print(
            f"GitHub CLI error. Task saved locally only. Ensure `gh auth login` is run."
        )
        print(f"Error details: {e.stderr}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Delegate tasks to the Guild via Federation Contracts"
    )
    parser.add_argument(
        "--topic", required=True, help="Short topic or title of the task"
    )
    parser.add_argument(
        "--query",
        required=True,
        help="Detailed instructions/query for the Guild agents",
    )

    args = parser.parse_args()

    # 1. Generate compliant payload
    payload = generate_seed_payload(args.topic, args.query)

    # 2. Save local artifact (Option B)
    HANDOFF_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{payload['seed_id']}.json"
    filepath = HANDOFF_DIR / filename

    with open(filepath, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"Local contract written to: {filepath.relative_to(REPO_ROOT)}")

    # 3. Dispatch via GitHub (Option A)
    dispatch_to_github(payload)


if __name__ == "__main__":
    main()
