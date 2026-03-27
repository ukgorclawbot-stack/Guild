import sys
from pathlib import Path
import re

REPO_ROOT = Path(__file__).parent.parent.parent
SESSION_LOG = REPO_ROOT / "docs/planning/prompting/queue/SESSION_LOG.md"

def analyze_stress():
    if not SESSION_LOG.exists():
        print("Session log not found.")
        return 0.0

    content = SESSION_LOG.read_text(encoding="utf-8")
    lines = content.splitlines()
    recent_lines = lines[-200:]
    
    error_patterns = [
        r"FAILED",
        r"ValidationError",
        r"denied by policy",
        r"CommandNotFoundException",
        r"blocked",
        r"safety_stop"
    ]
    
    error_count = 0
    for line in recent_lines:
        if any(re.search(p, line, re.IGNORECASE) for p in error_patterns):
            error_count += 1
            
    # Heuristic: > 5 errors in 200 lines indicates high stress/friction
    stress_score = min(1.0, error_count / 10.0)
    
    print(f"Recent lines analyzed: 200")
    print(f"Friction signals detected: {error_count}")
    print(f"Workload Stress Score: {stress_score:.2f}")
    
    if stress_score > 0.5:
        print("ADVICE: High friction detected. Consider slowing down or auditing recent changes.")
    else:
        print("ADVICE: Low friction. Continue as planned.")
    
    return stress_score

if __name__ == "__main__":
    analyze_stress()
