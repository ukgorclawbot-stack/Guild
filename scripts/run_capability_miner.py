import json
import sys
import os
from pathlib import Path

# Add plugins dir to sys path so we can import capability_miner
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from plugins.capability_miner.plugin import CapabilityMinerPlugin


def main():
    print("Initializing Capability Miner...")
    miner = CapabilityMinerPlugin()

    # We want to scan specific sub-modules within AAS
    modules = [
        "AaroneousAutomationSuite/scripts",
        "AaroneousAutomationSuite/evals",
        "AaroneousAutomationSuite/UiAuditRunner",
        "AaroneousAutomationSuite/AndroidApp",
    ]

    for module in modules:
        print(f"\n{'=' * 60}")
        print(f"MINING MODULE: {module}")
        print(f"{'=' * 60}")

        roots = miner._resolve_repo_roots([module])
        if not roots:
            print(f"Could not resolve root for {module}")
            continue

        repo_path = roots[0][1]
        py_files = list(miner._iter_python_files(repo_path))
        print(f"Found {len(py_files)} python files in {repo_path}")

        scan_results = miner.scan(repos=[module])
        print(
            f"Discovered {scan_results.get('candidate_count', 0)} function candidates."
        )

        suggestions = miner.suggest(repos=[module], limit=10)
        proposals = suggestions.get("proposals", [])

        print(f"\nTop {len(proposals)} highest-potential capabilities for {module}:\n")
        for s in proposals:
            print(f"Capability: {s['derived_capability']}")
            print(f"   Score: {s['score']}")
            print(f"   Source: {s['repo']} -> {s['file_path']}:{s['line_number']}")
            print(f"   Signature: {s['signature']}")
            print("-" * 60)


if __name__ == "__main__":
    main()
