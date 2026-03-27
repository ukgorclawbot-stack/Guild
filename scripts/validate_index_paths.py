import sys
import re
from pathlib import Path
import argparse

def validate_index(index_path: Path):
    if not index_path.exists():
        print(f"Error: Index file {index_path} not found.")
        return False

    content = index_path.read_text(encoding="utf-8")
    lines = content.split('\n')
    
    repo_root = index_path.resolve().parent.parent
    current_dir = Path("")
    
    missing_files = []
    found_count = 0
    total_count = 0
    
    for line in lines:
        # Check for directory header like **`core/managers/`** or **`core/`**
        dir_match = re.search(r'\*\*`([^`"]+/)`\*\*', line)
        if dir_match:
            current_dir = Path(dir_match.group(1))
            continue
            
        # Match files in backticks like `tasks.py`
        file_matches = re.findall(r'`([^`"\s]+\.[a-z0-9]+)`', line)
        for f in file_matches:
            # Skip if it's a directory header (already handled or not a file)
            if f.endswith('/'): continue
            
            total_count += 1
            # Clean up f
            f = f.strip(".")
            
            # Try combined path
            test_path = repo_root / current_dir / f
            if test_path.exists():
                found_count += 1
            else:
                # Try relative to repo root directly
                if (repo_root / f).exists():
                    found_count += 1
                elif (index_path.parent / f).exists():
                    found_count += 1
                else:
                    missing_files.append(str(current_dir / f))
                    
    if missing_files:
        print(f"Validation failed. {len(missing_files)} missing files found in {index_path.name}:")
        for mf in missing_files:
            print(f"  - {mf}")
        return False
    
    print(f"Validation success. All {found_count} paths in {index_path.name} exist.")
    return True

def main():
    parser = argparse.ArgumentParser(description="Validate paths in an index file.")
    parser.add_argument("--index", type=str, required=True, help="Path to the index file.")
    args = parser.parse_args()
    
    index_path = Path(args.index)
    if not validate_index(index_path):
        sys.exit(1)

if __name__ == "__main__":
    main()
