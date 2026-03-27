import json
import sys
import re
from pathlib import Path
from datetime import datetime, timezone

REPO_ROOT = Path(__file__).parent.parent.parent
OMNI_PATH = REPO_ROOT / "docs/planning/OMNIDIRECTIONAL_DISCOVERY_ROADMAP_2026.md"
ARCHIVE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_ARCHIVE_V1.jsonl"

def load_jsonl_vectors(path: Path):
    if not path.exists():
        return []
    vectors = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                item = record.get("item", {})
                obj = item.get("objective", "")
                if obj.startswith("Advance Omni-vector: "):
                    vector_text = obj.replace("Advance Omni-vector: ", "").strip()
                    vectors.append(vector_text)
            except json.JSONDecodeError:
                continue
    return vectors

def sync_omni():
    done_vectors = load_jsonl_vectors(ARCHIVE_PATH)
    if not done_vectors:
        print("No completed Omni-vectors found in archive.")
        return True

    if not OMNI_PATH.exists():
        print("Omni-map not found.")
        return False

    content = OMNI_PATH.read_text(encoding="utf-8")
    lines = content.splitlines()
    new_lines = []
    updated_count = 0
    
    for line in lines:
        new_line = line
        if line.strip().startswith("- "):
            # Check if this vector is done
            for dv in done_vectors:
                # Match line text (ignoring checkboxes) against dv
                clean_line = re.sub(r'^- (\[ \] |\[x\] |✅ )?', '', line).strip()
                if dv == clean_line or dv in clean_line:
                    if not any(m in line for m in ["[x]", "✅"]):
                        new_line = line.replace("- ", "- [x] ", 1)
                        updated_count += 1
                    break
        new_lines.append(new_line)

    if updated_count > 0:
        OMNI_PATH.write_text("\n".join(new_lines), encoding="utf-8")
        print(f"Marked {updated_count} vectors as completed in Omni-map.")
    else:
        print("No updates needed for Omni-map.")
        
    return True

if __name__ == "__main__":
    sync_omni()
