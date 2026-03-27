import json
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
ARCHIVE_PATH = REPO_ROOT / "docs/planning/prompting/queue/ARCHIVE_DONE_V1.json"

def extract_lessons():
    print("Extracting Strategy Context Packs (Lessons Learned)...")
    
    if not ARCHIVE_PATH.exists():
        print("Archive not found.")
        return

    try:
        with open(ARCHIVE_PATH, "r", encoding="utf-8") as f:
            archive = json.load(f)
    except Exception as e:
        print(f"Error loading archive: {e}")
        return

    lessons = []
    for item in archive:
        notes = item.get("item", {}).get("notes", "")
        if notes:
            lessons.append(f"Lesson from {item.get('item', {}).get('work_id')}: {notes}")

    if lessons:
        print(f"Extracted {len(lessons)} lessons.")
        for l in lessons[-5:]: # Show last 5
            print(f"  - {l}")
    else:
        print("No lessons found in archive notes.")

if __name__ == "__main__":
    extract_lessons()
