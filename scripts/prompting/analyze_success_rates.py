import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
LOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/SESSION_LOG.md"

def analyze_success_rates():
    print("Analyzing Task Success Rates...")
    
    if not LOG_PATH.exists():
        print("Session log not found.")
        return

    try:
        with open(LOG_PATH, "r", encoding="utf-8") as f:
            log_content = f.read()
    except Exception as e:
        print(f"Error reading log: {e}")
        return

    # Extract all work IDs and their results
    # Example log lines:
    # 2026-03-23T15:54:54Z Successfully completed tpl-omni-C0E995
    # 2026-03-23T15:54:54Z Validation FAILED for ...
    
    successes = re.findall(r"Successfully completed ([\w-]+)", log_content)
    failures = re.findall(r"Validation FAILED for ([\w-]+)", log_content)
    
    total_attempts = len(successes) + len(failures)
    if total_attempts == 0:
        print("No task attempts found in log.")
        return
        
    rate = (len(successes) / total_attempts) * 100
    
    print(f"Total Attempts: {total_attempts}")
    print(f"Successes: {len(successes)}")
    print(f"Failures: {len(failures)}")
    print(f"Success Rate: {rate:.2f}%")

if __name__ == "__main__":
    analyze_success_rates()
