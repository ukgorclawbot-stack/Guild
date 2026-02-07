#!/usr/bin/env python3
"""
Test script for optimization endpoints.

This script tests the optimization API endpoints directly to verify
they work correctly before integrating with the dashboard.
"""

import sys
from pathlib import Path
import json

# Add the project root to the path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from fastapi.testclient import TestClient
from core.web_server_optimization_endpoints import router
from fastapi import FastAPI


def test_optimization_endpoints():
    """Test optimization endpoints directly."""

    print("Testing optimization endpoints...")

    # Create a test app with just the optimization router
    app = FastAPI()
    app.include_router(router)

    # Create test client
    client = TestClient(app)

    # Test endpoints
    endpoints_to_test = [
        ("/api/optimization/status", "GET"),
        ("/api/optimization/metrics/current", "GET"),
        ("/api/optimization/improvements", "GET"),
        ("/api/optimization/config", "GET"),
        ("/api/optimization/diagnostics", "GET"),
    ]

    results = {}

    for endpoint, method in endpoints_to_test:
        try:
            print(f"Testing {method} {endpoint}...")

            if method == "GET":
                response = client.get(endpoint)
            else:
                response = client.post(endpoint)

            results[endpoint] = {
                "status_code": response.status_code,
                "success": response.status_code == 200,
                "response_size": len(response.content) if response.content else 0,
            }

            if response.status_code == 200:
                try:
                    data = response.json()
                    results[endpoint]["has_data"] = bool(data)
                    results[endpoint]["success_field"] = data.get("success", False)
                    print(f"  ✓ Success: {response.status_code}")
                except:
                    print(f"  ✓ Success: {response.status_code} (non-JSON response)")
            else:
                print(f"  ✗ Failed: {response.status_code}")
                try:
                    error_data = response.json()
                    results[endpoint]["error"] = error_data.get(
                        "detail", "Unknown error"
                    )
                    print(f"    Error: {error_data.get('detail', 'Unknown error')}")
                except:
                    print(f"    Error: HTTP {response.status_code}")

        except Exception as e:
            print(f"  ✗ Exception: {e}")
            results[endpoint] = {"status_code": None, "success": False, "error": str(e)}

    # Print summary
    print("\n" + "=" * 60)
    print("OPTIMIZATION ENDPOINTS TEST RESULTS")
    print("=" * 60)

    successful = sum(1 for r in results.values() if r.get("success", False))
    total = len(results)

    print(f"Endpoints tested: {total}")
    print(f"Successful: {successful}")
    print(f"Failed: {total - successful}")

    if successful == total:
        print("\n✓ All optimization endpoints are working correctly!")
        print("\nTo integrate with the running AAS Hub:")
        print("1. Restart the AAS Hub to pick up the new endpoints")
        print("2. The optimization tab in the dashboard should then work")
        print("3. Access the dashboard at http://localhost:5173")
    else:
        print(f"\n✗ {total - successful} endpoints failed")
        print("Check the errors above for details")

    # Save detailed results
    results_file = (
        project_root / "artifacts" / "optimization_endpoint_test_results.json"
    )
    results_file.parent.mkdir(exist_ok=True)

    with open(results_file, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nDetailed results saved to: {results_file}")

    return successful == total


if __name__ == "__main__":
    success = test_optimization_endpoints()
    sys.exit(0 if success else 1)
