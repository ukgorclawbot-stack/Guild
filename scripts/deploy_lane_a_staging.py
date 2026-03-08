#!/usr/bin/env python3
"""Deploy Lane A components to staging environment."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def verify_components() -> Dict[str, bool]:
    """Verify all Lane A components are importable and healthy."""
    results = {}
    
    try:
        from uaf.policy_orchestrator import PolicyOrchestrator
        _ = PolicyOrchestrator()
        results["PolicyOrchestrator"] = True
    except Exception as e:
        print(f"❌ PolicyOrchestrator failed: {e}")
        results["PolicyOrchestrator"] = False
    
    try:
        from uaf.policy_orchestrator import BudgetEnforcer
        _ = BudgetEnforcer()
        results["BudgetEnforcer"] = True
    except Exception as e:
        print(f"❌ BudgetEnforcer failed: {e}")
        results["BudgetEnforcer"] = False
    
    try:
        from uaf.policy_orchestrator import QualityGateRegistry
        _ = QualityGateRegistry()
        results["QualityGateRegistry"] = True
    except Exception as e:
        print(f"❌ QualityGateRegistry failed: {e}")
        results["QualityGateRegistry"] = False
    
    try:
        from uaf.orchestrator_telemetry import get_orchestrator_telemetry
        _ = get_orchestrator_telemetry()
        results["TelemetryAggregator"] = True
    except Exception as e:
        print(f"❌ TelemetryAggregator failed: {e}")
        results["TelemetryAggregator"] = False
    
    try:
        from scripts.aas_phase5_go_no_go import evaluate_go_no_go
        _ = evaluate_go_no_go
        results["Phase5Validator"] = True
    except Exception as e:
        print(f"❌ Phase5Validator failed: {e}")
        results["Phase5Validator"] = False
    
    return results


def setup_telemetry_directory(env: str) -> Path:
    """Create telemetry output directory for staging environment."""
    telemetry_path = REPO_ROOT / "telemetry" / env
    telemetry_path.mkdir(parents=True, exist_ok=True)
    print(f"✅ Telemetry directory: {telemetry_path}")
    return telemetry_path


def create_deployment_manifest(env: str, components: Dict[str, bool], telemetry_path: Path) -> None:
    """Create deployment manifest JSON."""
    manifest = {
        "deployment_timestamp": datetime.now().isoformat(),
        "environment": env,
        "lane": "A",
        "components": components,
        "telemetry_path": str(telemetry_path),
        "all_healthy": all(components.values()),
        "version": "v1.0.0-lane-a-staging"
    }
    
    manifest_path = REPO_ROOT / f"deployment_manifest_{env}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    
    print(f"✅ Deployment manifest: {manifest_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Deploy Lane A to staging environment")
    parser.add_argument("--env", default="staging", help="Environment name")
    args = parser.parse_args()
    
    print("=" * 80)
    print("🚀 AAS Lane A Staging Deployment")
    print("=" * 80)
    print()
    
    # Step 1: Verify components
    print("Step 1: Verifying Lane A components...")
    components = verify_components()
    
    healthy_count = sum(components.values())
    total_count = len(components)
    
    print()
    print(f"Component Health: {healthy_count}/{total_count}")
    for component, healthy in components.items():
        status = "✅" if healthy else "❌"
        print(f"  {status} {component}")
    
    if not all(components.values()):
        print()
        print("❌ Deployment FAILED: Not all components are healthy")
        return 1
    
    print()
    
    # Step 2: Setup telemetry directory
    print("Step 2: Setting up telemetry directory...")
    telemetry_path = setup_telemetry_directory(args.env)
    print()
    
    # Step 3: Create deployment manifest
    print("Step 3: Creating deployment manifest...")
    create_deployment_manifest(args.env, components, telemetry_path)
    print()
    
    # Step 4: Summary
    print("=" * 80)
    print("✅ Lane A Deployment to Staging: SUCCESS")
    print("=" * 80)
    print()
    print("Next Steps:")
    print("  1. Run staging workload:")
    print(f"     python scripts/aas_orchestrate_autonomy.py --env {args.env} --duration 8h")
    print()
    print("  2. Monitor telemetry collection:")
    print(f"     Get-Content {telemetry_path}/routing_decisions.jsonl -Tail 10 -Wait")
    print()
    print("  3. After collecting 50+ samples, run Phase 5 validator:")
    print(f"     python scripts/aas_phase5_go_no_go.py --baseline-claim-rate 10 --min-tasks 50")
    print()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
