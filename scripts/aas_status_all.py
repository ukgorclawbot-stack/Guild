#!/usr/bin/env python3
"""
AAS Suite-Wide Status Aggregator

Shows the health and latest status of all autonomous module runners.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path


MODULES = [
    "Library",
    "Merlin",
    "Maelstrom",
    "Workbench",
    "MyFortress",
    "Guild",
    "AndroidApp",
]


def format_timestamp(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except Exception:
        return iso


def display_module_status(module_name: str, autonomy_dir: Path) -> None:
    pattern = f"{module_name.lower()}_cycle_*.json"
    reports = sorted(autonomy_dir.glob(pattern))
    
    if not reports:
        print(f"⚪ {module_name:<15} Never run")
        return
    
    latest = reports[-1]
    try:
        data = json.loads(latest.read_text(encoding="utf-8"))
        cycle_id = data.get("cycle_id", "unknown")
        started = format_timestamp(data.get("started_utc", ""))
        throttled = data.get("throttled", False)
        
        tasks = data.get("tasks", [])
        ok_count = sum(1 for t in tasks if t.get("status") == "ok")
        failed_count = sum(1 for t in tasks if t.get("status") == "failed")
        skipped_count = sum(1 for t in tasks if t.get("status") == "skipped")
        
        if failed_count == 0 and not throttled:
            icon = "✅"
        elif failed_count > 0:
            icon = "❌"
        elif throttled:
            icon = "⚠️ "
        else:
            icon = "🟡"
        
        status_str = f"{ok_count} ok, {failed_count} failed, {skipped_count} skipped"
        if throttled:
            status_str += " [THROTTLED]"
        
        print(f"{icon} {module_name:<15} {status_str}")
        print(f"   Last: {started}")
        
    except Exception as e:
        print(f"❓ {module_name:<15} Error: {str(e)[:50]}")


def main():
    suite_root = Path(__file__).resolve().parents[1]  # Go up to AAS root
    autonomy_dir = suite_root / "runs" / "autonomy"
    
    print("=" * 80)
    print("📊 AAS Suite-Wide Autonomous Status")
    print("=" * 80)
    print()
    
    if not autonomy_dir.exists():
        print("❌ No runs/autonomy directory found.")
        print("   No modules have executed autonomous cycles yet.")
        return
    
    for module in MODULES:
        display_module_status(module, autonomy_dir)
        print()
    
    print("=" * 80)
    print("ℹ️  To run all modules once:")
    print("   python scripts/aas_orchestrate_autonomy.py")
    print()
    print("ℹ️  To run specific module:")
    print("   python <Module>/scripts/<module>_autonomous.py --once")


if __name__ == "__main__":
    main()
