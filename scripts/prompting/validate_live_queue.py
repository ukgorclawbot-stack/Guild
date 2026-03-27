import json
import sys
from pathlib import Path
import jsonschema

REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"
STATUS_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json"
QUEUE_SCHEMA_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.schema.json"
STATUS_SCHEMA_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.schema.json"

def load_json(path: Path):
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return None

def validate():
    queue = load_json(QUEUE_PATH)
    status = load_json(STATUS_PATH)
    queue_schema = load_json(QUEUE_SCHEMA_PATH)
    status_schema = load_json(STATUS_SCHEMA_PATH)
    
    if not all([queue, status, queue_schema, status_schema]):
        print("Error: Missing files for validation.")
        return False
        
    try:
        jsonschema.validate(instance=queue, schema=queue_schema)
        print("Queue schema validation PASSED.")
    except jsonschema.ValidationError as e:
        print(f"Queue schema validation FAILED: {e.message}")
        return False
        
    try:
        jsonschema.validate(instance=status, schema=status_schema)
        print("Status schema validation PASSED.")
    except jsonschema.ValidationError as e:
        print(f"Status schema validation FAILED: {e.message}")
        return False
        
    return True

if __name__ == "__main__":
    if not validate():
        sys.exit(1)
    sys.exit(0)
