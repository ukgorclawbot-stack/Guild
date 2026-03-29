#!/usr/bin/env python3
"""
Aaroneous Automation Suite -> Azure DevOps Boards Sync
Parses NEXT_ACTIONS_CHECKLIST markdown files and creates Work Items in ADO.
"""
import os
import re
import argparse
from pathlib import Path

try:
    from azure.devops.connection import Connection
    from msrest.authentication import BasicAuthentication
    from azure.devops.v7_1.work_item_tracking.models import JsonPatchOperation
    HAS_ADO = True
except ImportError:
    HAS_ADO = False

def parse_markdown_checklist(filepath: str) -> list:
    """Extract tasks and headers from the checklist."""
    content = Path(filepath).read_text(encoding="utf-8")
    tasks = []
    current_epic = "AAS Core"
    current_feature = "General Integration"
    
    for line in content.split("\n"):
        line = line.strip()
        if line.startswith("# "):
            current_epic = line.replace("# ", "").strip()
        elif line.startswith("## "):
            current_feature = line.replace("## ", "").strip()
        elif line.startswith("- [ ]") or line.startswith("- [x]"):
            is_done = line.startswith("- [x]")
            title = line.replace("- [ ]", "").replace("- [x]", "").strip()
            if title:
                tasks.append({
                    "epic": current_epic,
                    "feature": current_feature,
                    "title": title,
                    "state": "Done" if is_done else "To Do"
                })
    return tasks

def sync_to_ado(tasks: list, org_url: str, pat: str, project: str):
    """Sync parsed tasks to Azure DevOps boards."""
    if not HAS_ADO:
        print("Please install azure-devops package: pip install azure-devops")
        return
        
    credentials = BasicAuthentication('', pat)
    connection = Connection(base_url=org_url, creds=credentials)
    wit_client = connection.clients.get_work_item_tracking_client()
    
    print(f"Connected to ADO. Syncing {len(tasks)} tasks to project: {project}")
    
    for task in tasks:
        # Construct the JSON patch for the ADO REST API
        patch_document = [
            JsonPatchOperation(
                op="add",
                path="/fields/System.Title",
                value=f"[{task['feature']}] {task['title']}"
            ),
            JsonPatchOperation(
                op="add",
                path="/fields/System.State",
                value=task['state']
            )
        ]
        
        try:
            # Create a Task work item
            work_item = wit_client.create_work_item(
                document=patch_document,
                project=project,
                type="Task"
            )
            print(f"Created Task {work_item.id}: {task['title']}")
        except Exception as e:
            print(f"Failed to create task: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sync Markdown to ADO Boards")
    parser.add_argument("--file", type=str, default="NEXT_ACTIONS_CHECKLIST_2026_03_27.md")
    parser.add_argument("--project", type=str, required=False, help="ADO Project Name")
    parser.add_argument("--dry-run", action="store_true", help="Print tasks without syncing")
    args = parser.parse_args()
    
    org_url = os.getenv("ADO_ORGANIZATION_URL")
    pat = os.getenv("ADO_PERSONAL_ACCESS_TOKEN")
    
    tasks = parse_markdown_checklist(args.file)
    
    if args.dry_run or not org_url or not pat or not args.project:
        print(f"DRY RUN (or missing credentials) - Extracted {len(tasks)} tasks:")
        for t in tasks[:5]:
            print(f"  [{t['state']}] {t['epic']} -> {t['feature']} -> {t['title']}")
        if len(tasks) > 5:
            print(f"  ... and {len(tasks) - 5} more.")
        print("\nTo actually sync, set ADO_ORGANIZATION_URL, ADO_PERSONAL_ACCESS_TOKEN and pass --project")
    else:
        sync_to_ado(tasks, org_url, pat, args.project)
