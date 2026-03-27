import re
import json
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
ROADMAP_PATH = REPO_ROOT / "docs/planning/OMNIDIRECTIONAL_DISCOVERY_ROADMAP_2026.md"
BACKLOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/BACKLOG_POOL_V1.json"

def plan_from_omni():
    print("Parsing OMNIDIRECTIONAL_DISCOVERY_ROADMAP_2026.md...")
    
    if not ROADMAP_PATH.exists():
        print("Roadmap not found.")
        return

    with open(ROADMAP_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    # Find unchecked items [ ]
    # Example: - [ ] **Discovery Vector**: ...
    items = re.findall(r"- \[ \] \*\*(.+?)\*\*: (.+)", content)
    
    if not items:
        print("No new vector items found.")
        return

    print(f"Found {len(items)} potential tasks.")
    
    # Load backlog
    try:
        with open(BACKLOG_PATH, "r", encoding="utf-8") as f:
            backlog = json.load(f)
    except Exception as e:
        print(f"Error loading backlog: {e}")
        backlog = {"items": []}

    existing_ids = {item.get("template_id") for item in backlog.get("items", [])}
    
    new_tasks = []
    for vector, objective in items:
        # Generate a stable ID based on vector name
        safe_vector = re.sub(r"\W+", "_", vector).upper()
        template_id = f"tpl-omni-auto-{safe_vector}"
        
        if template_id not in existing_ids:
            task = {
                "template_id": template_id,
                "priority": "medium",
                "lane": "B",
                "objective": f"Advance Omni-vector ({vector}): {objective}",
                "file_scope": [],
                "validation_commands": ["python scripts/prompting/validate_live_queue.py"]
            }
            new_tasks.append(task)
            backlog["items"].append(task)

    if new_tasks:
        with open(BACKLOG_PATH, "w", encoding="utf-8") as f:
            json.dump(backlog, f, indent=2)
        print(f"Added {len(new_tasks)} new tasks to backlog.")
    else:
        print("No new tasks added (all already exist in backlog).")

if __name__ == "__main__":
    plan_from_omni()
