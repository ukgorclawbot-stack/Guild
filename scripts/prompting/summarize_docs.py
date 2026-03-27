import sys
import os
from pathlib import Path
import re

def summarize(doc_path: Path):
    if not doc_path.exists():
        return "Error: Document not found."
    
    content = doc_path.read_text(encoding="utf-8")
    lines = content.splitlines()
    
    # Simple heuristic summary: title, first paragraph, and major headers
    title = ""
    for line in lines:
        if line.startswith("# "):
            title = line[2:].strip()
            break
            
    headers = [l[3:].strip() for l in lines if l.startswith("## ")]
    
    summary = []
    if title: summary.append(f"Title: {title}")
    summary.append(f"Length: {len(content)} chars / {len(lines)} lines")
    if headers:
        summary.append("Major Sections: " + ", ".join(headers[:5]))
    
    # Find first non-empty paragraph after title
    found_title = False
    for line in lines:
        if line.startswith("# "):
            found_title = True
            continue
        if found_title and line.strip() and not line.startswith("#"):
            summary.append(f"Summary Start: {line.strip()[:150]}...")
            break
            
    return "\n".join(summary)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python summarize_docs.py <path>")
        sys.exit(1)
    print(summarize(Path(sys.argv[1])))
