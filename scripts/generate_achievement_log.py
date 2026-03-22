import os
import sys
from pathlib import Path

# Ensure we can import core modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.achievements.manager import AchievementManager

def main():
    manager = AchievementManager.get_instance()
    achievements = manager.get_all_achievements()
    
    output_path = Path("docs/planning/GRAND_ACHIEVEMENTS_LOG.md")
    
    lines = [
        "# AAS Grand Achievements & Milestones Log",
        "",
        "**Status**: Auto-Generated Active Tracking  ",
        "**Purpose**: To track the qualitative, behavioral, and highly ambitious functional milestones that define the ultimate realization of the Aaroneous Automation Suite (AAS) and its sub-modules. These milestones represent the shift from a pure software tool to a living, evolving, and omnipresent digital entity.",
        "",
        "---",
        ""
    ]
    
    # Group by category
    from collections import defaultdict
    categories = defaultdict(list)
    for ach in achievements:
        categories[ach["category"]].append(ach)
        
    category_titles = {
        "behavioral": "Behavioral & Personality Milestones",
        "platform": "Platform & Omnipresence Milestones",
        "autonomy": "Autonomy & Self-Transcendence Milestones",
        "meta": "Meta & Ecosystem Milestones"
    }
    
    for cat_key, cat_title in category_titles.items():
        if cat_key not in categories:
            continue
            
        lines.append(f"## {cat_title}")
        lines.append("")
        
        # Sort unlocked first, then by title
        cat_achievements = sorted(categories[cat_key], key=lambda x: (not x["unlocked"], x["title"]))
        
        for ach in cat_achievements:
            checkbox = "[x]" if ach["unlocked"] else "[ ]"
            secret_flag = "[SECRET] " if ach["is_secret"] and not ach["unlocked"] else ""
            title = ach["title"]
            desc = ach["description"]
            score = f"({ach['gamerscore']}G)"
            
            lines.append(f"- {checkbox} **{secret_flag}{title}** {score}: {desc}")
            
        lines.append("")
        
    # Write to file
    output_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Successfully generated {output_path}")

if __name__ == "__main__":
    main()
