import json
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
STATUS_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json"

def show_dashboard():
    print("=== AAS LIVE BATCH DASHBOARD ===")
    
    if not STATUS_PATH.exists():
        print("Status file not found.")
        return

    try:
        with open(STATUS_PATH, "r", encoding="utf-8") as f:
            status = json.load(f)
    except Exception as e:
        print(f"Error loading status: {e}")
        return

    print(f"Queue ID: {status.get('queue_id')}")
    print(f"Session State: {status.get('session_state')}")
    print(f"Active Work ID: {status.get('active_work_id', 'None')}")
    print(f"Last Heartbeat: {status.get('last_heartbeat_utc')}")
    print("-" * 30)
    
    last_result = status.get('last_result', {})
    print(f"Last Decision: {last_result.get('decision')}")
    print(f"Last Notes: {last_result.get('notes')}")
    print("-" * 30)

if __name__ == "__main__":
    show_dashboard()
