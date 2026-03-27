import sys
from pathlib import Path

file_path = Path(r"C:\Dev library\AaroneousAutomationSuite\scripts\guild_idle_scheduler.py")
content = file_path.read_text(encoding="utf-8")
lines = content.splitlines()

new_lines = []
for line in lines:
    stripped = line.strip()
    if stripped.startswith('print("DEBUG:') or stripped.startswith('print(f"DEBUG:'):
        continue
    new_lines.append(line)

file_path.write_text("
".join(new_lines) + "
", encoding="utf-8")
