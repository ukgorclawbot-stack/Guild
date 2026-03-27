import os
import subprocess
from pathlib import Path

def verify_prompt_ops():
    print("Running Prompt Ops Verification...")
    
    # Check for git drift (simple version)
    try:
        result = subprocess.run(["git", "diff", "--name-only"], capture_output=True, text=True, check=True)
        changed_files = result.stdout.splitlines()
        if changed_files:
            print("Detected unstaged changes:")
            for f in changed_files:
                print(f"  - {f}")
        else:
            print("No git drift detected.")
    except Exception as e:
        print(f"Error checking git drift: {e}")

    # Check for mandatory files
    mandatory_files = [
        "docs/planning/prompting/PROMPT_QUALITY_CHECKLIST.md",
        "docs/planning/prompting/PROMPT_PACKET_SCHEMA_V1.json"
    ]
    
    for f in mandatory_files:
        if Path(f).exists():
            print(f"PASSED: {f} exists.")
        else:
            print(f"FAILED: {f} missing.")

if __name__ == "__main__":
    verify_prompt_ops()
