import json
import argparse
from pathlib import Path
from datetime import datetime, timezone

REPO_ROOT = Path(__file__).parent.parent.parent
ARCHIVE_PATH = REPO_ROOT / "docs/planning/prompting/queue/ARCHIVE_DONE_V1.json"
LOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/SESSION_LOG.md"

def generate_report(output_path=None):
    print("Generating Autonomous Dev Executive Status Report...")
    
    # Load archive
    try:
        with open(ARCHIVE_PATH, "r", encoding="utf-8") as f:
            archive = json.load(f)
    except Exception as e:
        print(f"Error loading archive: {e}")
        archive = []

    # Count achievements (done items)
    done_count = len(archive)
    
    # In a real implementation, we would filter by date, 
    # but for now we'll just show the latest 5.
    recent_items = archive[-5:] if archive else []
    
    report = [
        "# Autonomous Dev Executive Status Report",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Summary Metrics",
        f"- Total Tasks Completed: {done_count}",
        "- Bugs Healed: N/A (Feature pending)",
        "- API Costs (Estimated): N/A (Feature pending)",
        "",
        "## Recent Achievements"
    ]
    
    for item in reversed(recent_items):
        work_id = item.get("item", {}).get("work_id", "Unknown")
        objective = item.get("item", {}).get("objective", "No objective")
        report.append(f"- **{work_id}**: {objective}")
    
    content = "\n".join(report)
    
    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Report saved to {output_path}")
    else:
        print(content)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=str, help="Path to save the report")
    args = parser.parse_args()
    generate_report(args.output)
