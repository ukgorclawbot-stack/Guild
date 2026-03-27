import json
import re
import hashlib
from pathlib import Path
from collections import defaultdict

def get_mapping(ach_id: str) -> str:
    # Explicit map for base achievements
    mapping = {
        "AAS_BEH_CONVERSATION_FLUENCY": "Frontier 8: Human-AI Collaboration Design",
        "AAS_BEH_EMERGENT_PERSONALITY": "Frontier 8: Human-AI Collaboration Design",
        "AAS_BEH_LIFE_MANAGER": "Frontier 5: Health, Wellness, and Human Sustainability",
        "AAS_BEH_PUBLIC_ACK": "Frontier 10: Governance and Public-Standard Influence",
        "AAS_PLAT_BASE_OS": "Frontier 2: Full-Spectrum Automation",
        "AAS_PLAT_MOBILE_GENESIS": "AndroidApp (Mobile + Edge Interaction)",
        "AAS_PLAT_AUTOMOTIVE_MARINE": "Frontier 6: Mobility & Automotive Systems",
        "AAS_PLAT_OMNI_INTERFACE": "Workbench (Developer Velocity System)",
        "AAS_PLAT_DYNAMIC_GUI": "Frontier 8: Human-AI Collaboration Design",
        "AAS_AUT_UPTIME_WEEK": "Guild (Production Reliability Core)",
        "AAS_AUT_UPTIME_MONTH": "Guild (Production Reliability Core)",
        "AAS_AUT_UPTIME_YEAR": "Guild (Production Reliability Core)",
        "AAS_AUT_LIVE_PATCH": "Frontier 1: Lifecycle Intelligence",
        "AAS_AUT_SELF_REPLICATION": "Frontier 3: Program Engineering at Scale",
        "AAS_AUT_ZERO_CLICK_DEPLOY": "Frontier 2: Full-Spectrum Automation",
        "AAS_META_JESTER": "Frontier 8: Human-AI Collaboration Design",
        "AAS_META_HELLO_WORLD": "Merlin (Research Manager)",
        "AAS_META_MULTIPASS": "Frontier 2: Full-Spectrum Automation",
        "AAS_UX_MIMIC": "Frontier 8: Human-AI Collaboration Design",
        "AAS_UX_CHIMERA": "Frontier 8: Human-AI Collaboration Design",
        "AAS_UX_MARIONETTE": "Frontier 2: Full-Spectrum Automation",
        
        # The 10 Omni-map specific ones map perfectly to themselves
        "AAS_OMNI_FR1_LIFECYCLE": "Frontier 1: Lifecycle Intelligence",
        "AAS_OMNI_FR2_AUTOMATION": "Frontier 2: Full-Spectrum Automation",
        "AAS_OMNI_FR3_ENGINEERING": "Frontier 3: Program Engineering at Scale",
        "AAS_OMNI_FR4_EDUCATION": "Frontier 4: Education & Skill Acceleration",
        "AAS_OMNI_FR5_WELLNESS": "Frontier 5: Health, Wellness, and Human Sustainability",
        "AAS_OMNI_FR6_MOBILITY": "Frontier 6: Mobility & Automotive Systems",
        "AAS_OMNI_FR7_MULTI_AGENT": "Frontier 7: Multi-Agent Intelligence",
        "AAS_OMNI_FR8_COLLABORATION": "Frontier 8: Human-AI Collaboration Design",
        "AAS_OMNI_FR9_ECONOMICS": "Frontier 9: Economic Optimization",
        "AAS_OMNI_FR10_GOVERNANCE": "Frontier 10: Governance and Public-Standard Influence",
    }
    return mapping.get(ach_id, "General / Unmapped")

def is_valid_frontier_header(line: str) -> bool:
    valid_starts = [
        "### Frontier ",
        "## AaroneousAutomationSuite",
        "## Guild ",
        "## Merlin ",
        "## Maelstrom ",
        "## MyFortress ",
        "## Workbench ",
        "## AndroidApp ",
        "## Library "
    ]
    return any(line.startswith(start) for start in valid_starts)

def extract_vectors_from_markdown(omni_path: Path):
    content = omni_path.read_text(encoding="utf-8")
    lines = content.split('\n')
    
    current_frontier = None
    in_achievements_block = False
    
    vectors_by_frontier = defaultdict(list)
    
    for line in lines:
        stripped = line.strip()
        
        if stripped == "<!-- ACHIEVEMENTS:START -->":
            in_achievements_block = True
            continue
        if stripped == "<!-- ACHIEVEMENTS:END -->":
            in_achievements_block = False
            continue
            
        if in_achievements_block:
            continue
            
        if is_valid_frontier_header(line):
            current_frontier = line.replace("### ", "").replace("## ", "").strip()
            continue
            
        # Add bullets that appear under a valid header and represent actionable points
        if current_frontier and stripped.startswith("- "):
            vector_text = stripped[2:].strip()
            # Ignore bullet points that are just single words or too short to be vectors
            # Also ignore the specific decision classes which are meta-rules
            if len(vector_text) > 15 and not vector_text.startswith("**Scale**:"):
                vectors_by_frontier[current_frontier].append(vector_text)
            
    return vectors_by_frontier

def update_registry_with_vectors(omni_path: Path):
    registry_path = Path("core/achievements/registry.json")
    with open(registry_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    for ach in data["achievements"]:
        if "omni_frontier" not in ach or not ach["omni_frontier"]:
            ach["omni_frontier"] = get_mapping(ach["id"])
            
    # Extract vectors from the Omni-Map
    vectors_by_frontier = extract_vectors_from_markdown(omni_path)
    
    # Map of exact vector text -> True
    existing_vectors = {ach.get("omni_vector") for ach in data["achievements"] if ach.get("omni_vector")}
    
    new_achievements = []
    for frontier, vectors in vectors_by_frontier.items():
        for vector_text in vectors:
            if vector_text in existing_vectors:
                continue
                
            # Create a unique ID based on the text hash
            h = hashlib.md5(vector_text.encode("utf-8")).hexdigest()[:6].upper()
            ach_id = f"AAS_VEC_{h}"
            
            # Create a short title
            words = vector_text.split()
            title = " ".join(words[:4]).strip(".,;:()")
            if len(words) > 4:
                title += "..."
                
            new_ach = {
                "id": ach_id,
                "title": title,
                "description": f"Vector Plotted: {vector_text}",
                "category": "meta",
                "gamerscore": 10,
                "is_secret": False,
                "icon_id": "crosshair",
                "omni_frontier": frontier,
                "omni_vector": vector_text
            }
            new_achievements.append(new_ach)
            existing_vectors.add(vector_text)
            
    if new_achievements:
        data["achievements"].extend(new_achievements)
        print(f"Generated {len(new_achievements)} new vector achievements.")
        
    with open(registry_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        
    return data["achievements"]

def sync_omni_map(omni_path: Path, achievements: list):
    content = omni_path.read_text(encoding="utf-8")
    
    # Group achievements by frontier
    mapped = defaultdict(list)
    for ach in achievements:
        if "omni_frontier" in ach:
            mapped[ach["omni_frontier"]].append(ach)
            
    lines = content.split('\n')
    new_lines = []
    
    in_achievements_block = False
    
    for i, line in enumerate(lines):
        if line.strip() == "<!-- ACHIEVEMENTS:START -->":
            in_achievements_block = True
            continue
            
        if line.strip() == "<!-- ACHIEVEMENTS:END -->":
            in_achievements_block = False
            continue
            
        if in_achievements_block:
            continue
            
        new_lines.append(line)
        
        # Inject achievements if this is a matching header
        if is_valid_frontier_header(line):
            # Find which key in `mapped` matches this line best
            matched_key = None
            for key in mapped.keys():
                # Extract the core name to match exactly
                clean_key = key.split(":")[0] if "Frontier" in key else key.split(" ")[0]
                if clean_key in line:
                    matched_key = key
                    break
                    
            if matched_key and mapped[matched_key]:
                new_lines.append("")
                new_lines.append("<!-- ACHIEVEMENTS:START -->")
                new_lines.append("> 🏆 **Associated Achievements:**")
                
                # Sort: explicit 100G frontier ones first, then base ones, then vectors
                def sort_key(x):
                    is_omni = x["id"].startswith("AAS_OMNI")
                    is_vec = x["id"].startswith("AAS_VEC")
                    return (not is_omni, is_vec, x["title"])
                    
                frontier_achs = sorted(mapped[matched_key], key=sort_key)
                
                for ach in frontier_achs:
                    secret_flag = "[SECRET] " if ach.get("is_secret") else ""
                    new_lines.append(f"> - **{secret_flag}{ach['title']}** ({ach['gamerscore']}G): {ach['description']}")
                    
                new_lines.append("<!-- ACHIEVEMENTS:END -->")
                
    omni_path.write_text("\n".join(new_lines), encoding="utf-8")
    print(f"Synchronized {omni_path} with achievement mappings.")

if __name__ == "__main__":
    omni_path = Path("docs/planning/OMNIDIRECTIONAL_DISCOVERY_ROADMAP_2026.md")
    achs = update_registry_with_vectors(omni_path)
    sync_omni_map(omni_path, achs)
