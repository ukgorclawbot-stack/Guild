import json
import sys
import re
import argparse
import hashlib
from pathlib import Path
from datetime import datetime, timezone

REPO_ROOT = Path(__file__).parent.parent.parent
OMNI_PATH = REPO_ROOT / "docs/planning/OMNIDIRECTIONAL_DISCOVERY_ROADMAP_2026.md"
BACKLOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/BACKLOG_POOL_V1.json"

def load_json(path: Path):
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return None

def save_json(path: Path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def calculate_rice_score(reach=5, impact=5, confidence=0.8, effort=5, risk=1.0):
    """priority_score = ((Reach * Impact * Confidence) / Effort) * Risk multiplier"""
    return ((reach * impact * confidence) / effort) * risk

def autopopulate(target_pending=10, max_add=10):
    backlog = load_json(BACKLOG_PATH)
    if not backlog:
        print("Backlog pool not found.")
        return False

    if not OMNI_PATH.exists():
        print("Omni-map not found.")
        return False

    content = OMNI_PATH.read_text(encoding="utf-8")
    # Match bullet points that aren't marked with [x] or ✅
    # Looking for lines like "- **Title**: Description" or just "- Description"
    lines = content.split('\n')
    
    existing_ids = {item.get("template_id") for item in backlog.get("items", [])}
    
    added_count = 0
    current_frontier = "General"
    
    for line in lines:
        if added_count >= max_add:
            break
            
        if line.startswith("### Frontier"):
            current_frontier = line.replace("###", "").strip()
            continue
            
        # Basic regex to find actionable bullets that aren't completed
        # Matches "- Text" but not "- [x]" or "- ✅"
        match = re.match(r"^- (?!\[x\]|✅)(.+)", line)
        if match:
            text = match.group(1).strip()
            if len(text) < 15: continue # Skip very short meta-lines
            
            # Generate a stable ID
            h = hashlib.md5(text.encode("utf-8")).hexdigest()[:6].upper()
            template_id = f"tpl-omni-{h}"
            
            if template_id in existing_ids:
                continue
                
            # Create a basic work item template from the omni vector
            new_item = {
                "template_id": template_id,
                "state": "active",
                "priority": "medium",
                "lane": "B", # Default to Producer Intelligence for review
                "objective": f"Advance Omni-vector: {text}",
                "file_scope": ["docs/planning/**"], # Default scope
                "validation_commands": ["python scripts/prompting/validate_live_queue.py"],
                "rice_score": calculate_rice_score(), # Baseline score
                "frontier_ref": current_frontier
            }
            
            backlog["items"].append(new_item)
            existing_ids.add(template_id)
            added_count += 1

    if added_count > 0:
        backlog["updated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        save_json(BACKLOG_PATH, backlog)
        print(f"Autopopulated {added_count} new tasks from Omni-map.")
    else:
        print("No new tasks found in Omni-map to autopopulate.")
        
    return True

def main():
    parser = argparse.ArgumentParser(description="Autopopulate backlog from Omni-map.")
    parser.add_argument("--target-pending", type=int, default=10)
    parser.add_argument("--max-add", type=int, default=10)
    args = parser.parse_args()
    
    autopopulate(target_pending=args.target_pending, max_add=args.max_add)

if __name__ == "__main__":
    main()

