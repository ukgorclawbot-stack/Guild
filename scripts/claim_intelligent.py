#!/usr/bin/env python3
"""
Intelligent Task Claiming CLI

Usage:
    python scripts/claim_intelligent.py                    # Claim next best task
    python scripts/claim_intelligent.py --task AAS-123     # Claim specific task
    python scripts/claim_intelligent.py --agent "Claude"   # Claim as different agent
"""

import sys
import argparse
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from core.managers import ManagerHub
from loguru import logger
import json


def print_task_info(task: dict):
    """Print claimed task information."""
    print(f"✅ Successfully claimed task:")
    print(f"   ID: {task['id']}")
    print(f"   Title: {task['title']}")
    print(f"   Priority: {task.get('priority', 'N/A')}")


def print_intelligence_summary(report: dict):
    """Print intelligence report summary."""
    print(f"\n🧠 Intelligence Summary:")
    print(f"   Confidence: {report.get('confidence', 0.0):.2f}")
    
    analysis = report.get('analysis_performed', [])
    if analysis:
        print(f"   Analysis: {', '.join(analysis)}")
    
    recommendations = report.get('recommendations', [])
    if recommendations:
        print(f"   Recommendations: {len(recommendations)} items")
        for rec in recommendations[:2]:  # Show first 2
            print(f"     • {rec.get('message', 'N/A')}")
    
    task_intel = report.get('task_intelligence')
    if task_intel:
        print(f"   Task Complexity: {task_intel.get('complexity', 0.0):.2f}")
        recommended = task_intel.get('recommended_agent')
        if recommended:
            print(f"   Recommended Agent: {recommended}")


def main():
    """Main CLI function."""
    parser = argparse.ArgumentParser(description="Claim tasks intelligently")
    parser.add_argument("--task", "-t", help="Specific task ID to claim")
    parser.add_argument("--agent", "-a", default="GitHub Copilot", help="Agent name")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show full intelligence report")
    
    args = parser.parse_args()
    
    try:
        print(f"🤖 Claiming task as: {args.agent}")
        if args.task:
            print(f"🎯 Target task: {args.task}")
        else:
            print("🎯 Finding best available task...")
        
        # Initialize hub
        hub = ManagerHub.create()
        
        # Check if intelligent claiming is available
        if not hasattr(hub.tasks, 'claim_task_intelligently'):
            print("❌ Intelligent claiming not available, falling back to standard claiming")
            task = hub.tasks.claim_task(task_id=args.task, actor_name=args.agent)
            if task:
                print_task_info(task)
            else:
                print("ℹ️  No tasks available")
            return
        
        # Use intelligent claiming
        claimed_task, intelligence_report = hub.tasks.claim_task_intelligently(
            task_id=args.task,
            actor_name=args.agent
        )
        
        if claimed_task:
            print_task_info(claimed_task)
            print_intelligence_summary(intelligence_report)
            
            if args.verbose:
                print(f"\n📊 Full Intelligence Report:")
                print(json.dumps(intelligence_report, indent=2, default=str))
        else:
            print("ℹ️  No tasks available")
            if intelligence_report.get('error'):
                print(f"❌ Error: {intelligence_report['error']}")
            
            if args.verbose:
                print(f"\n📊 Intelligence Report:")
                print(json.dumps(intelligence_report, indent=2, default=str))
    
    except Exception as e:
        logger.error(f"Failed to claim task: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()