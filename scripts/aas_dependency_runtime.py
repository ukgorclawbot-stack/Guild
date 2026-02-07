"""Run dependency validation/installation before full startup."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from core.dependency_runtime import ensure_dependencies


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AAS Dependency Runtime")
    parser.add_argument("--force", action="store_true", help="Force install")
    parser.add_argument("--skip", action="store_true", help="Skip install")
    args = parser.parse_args(argv)

    project_root = Path(__file__).resolve().parent.parent
    result = ensure_dependencies(
        project_root,
        python_exe=sys.executable,
        auto_install=not args.skip,
        force=args.force,
    )
    print(result.to_dict())
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
