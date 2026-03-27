import json
import sys
from pathlib import Path
from datetime import datetime, timezone

REPO_ROOT = Path(__file__).parent.parent.parent
LOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/SESSION_LOG.md"
NOTES_PATH = REPO_ROOT / "docs/planning/prompting/queue/WATCHDOG_NOTES.md"

def generate_notes():
    if not LOG_PATH.exists():
        print("Session log not found.")
        return False

    lines = LOG_PATH.read_text(encoding="utf-8").splitlines()
    
    # Get the last 50 lines or lines from today
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    recent_lines = [l for l in lines if today_str in l]
    
    if not recent_lines:
        recent_lines = lines[-20:]

    summary = []
    summary.append(f"# Watchdog Session Notes: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC")
    summary.append("\n## Recent Activity Summary")
    
    cycles = [l for l in recent_lines if "WATCHDOG cycle" in l and "complete" in l]
    completes = [l for l in recent_lines if "Successfully completed" in l]
    fails = [l for l in recent_lines if "Validation FAILED" in l]
    refills = [l for l in recent_lines if "Refilled" in l]

    summary.append(f"- **Total Cycles (Recent)**: {len(cycles)}")
    summary.append(f"- **Tasks Completed**: {len(completes)}")
    summary.append(f"- **Validation Failures**: {len(fails)}")
    summary.append(f"- **Queue Refills**: {len(refills)}")

    if completes:
        summary.append("\n## Completed Tasks")
        for c in completes[-10:]:
            summary.append(f"- {c.split('completed ')[1]}")

    if fails:
        summary.append("\n## Blocked/Failed Tasks")
        for f in fails[-5:]:
            summary.append(f"- {f.split('FAILED for ')[1]}")

    NOTES_PATH.write_text("\n".join(summary), encoding="utf-8")
    print("Watchdog notes generated.")
    return True

if __name__ == "__main__":
    generate_notes()
