"""
Git Size Checker - AAS Utility

Uses WorkspaceCoordinator to verify that all files in the repository
respect the 100MB git-friendly size limit.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.workspace_manager import WorkspaceCoordinator
from loguru import logger


def main():
    coordinator = WorkspaceCoordinator(workspace_root=str(REPO_ROOT))
    report = coordinator.check_git_compatibility()

    print(f"\n--- Git Compatibility Report (Limit: {report['limit_mb']}MB) ---")
    if report["is_compatible"]:
        logger.success("All files are git-repo size-friendly!")
        sys.exit(0)
    else:
        logger.warning(f"Found {len(report['issues'])} size issues:")
        for issue in report["issues"]:
            print(f"  • {issue['path']}: {issue['size_mb']}MB")
            print(f"    Recommendation: {issue['recommendation']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
