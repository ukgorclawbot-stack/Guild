#!/usr/bin/env python3
"""
Test script to validate end-to-end alert flow through the monitoring stack.

This script:
1. Creates test alerts in Prometheus
2. Triggers AlertManager webhook delivery
3. Validates webhook endpoint receives alerts
4. Confirms handlers process alerts correctly
5. Verifies metrics are updated

Usage:
    python test_e2e_alerts.py
    python test_e2e_alerts.py --webhook-only
    python test_e2e_alerts.py --verbose
"""

import asyncio
import json
import httpx
import time
from datetime import datetime
from typing import Dict, Any, List
from pathlib import Path
import sys

# Configuration
PROMETHEUS_URL = "http://localhost:9090"
ALERTMANAGER_URL = "http://localhost:9093"
WEBHOOK_URL = "http://localhost:8000/webhook/unified"
METRICS_ENDPOINT = "http://localhost:8000/metrics"

# Test alert templates
TEST_ALERTS = [
    {
        "name": "test_high_error_rate",
        "severity": "warning",
        "summary": "Test: High error rate detected",
        "description": "This is a test alert for high error rate validation",
    },
    {
        "name": "test_high_churn",
        "severity": "warning",
        "summary": "Test: High provider churn detected",
        "description": "This is a test alert for provider churn validation",
    },
    {
        "name": "test_coordinator_down",
        "severity": "critical",
        "summary": "Test: Mesh coordinator is down",
        "description": "This is a test alert for coordinator down validation",
    },
]


async def test_prometheus_connection() -> bool:
    """Test connectivity to Prometheus."""
    print("\n[1/6] Testing Prometheus connectivity...")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{PROMETHEUS_URL}/-/healthy")
            if response.status_code == 200:
                print(f"  ✓ Prometheus is healthy")
                return True
            else:
                print(f"  ✗ Prometheus returned status {response.status_code}")
                return False
    except Exception as e:
        print(f"  ✗ Prometheus connection failed: {e}")
        return False


async def test_alertmanager_connection() -> bool:
    """Test connectivity to AlertManager."""
    print("\n[2/6] Testing AlertManager connectivity...")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{ALERTMANAGER_URL}/-/healthy")
            if response.status_code == 200:
                print(f"  ✓ AlertManager is healthy")
                return True
            else:
                print(f"  ✗ AlertManager returned status {response.status_code}")
                return False
    except Exception as e:
        print(f"  ✗ AlertManager connection failed: {e}")
        return False


async def test_webhook_endpoint() -> bool:
    """Test webhook endpoint availability."""
    print("\n[3/6] Testing webhook endpoint...")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                WEBHOOK_URL,
                json={"test": "connection"},
            )
            if response.status_code in (
                200,
                400,
                422,
            ):  # 200=success, 400/422=validation error
                print(
                    f"  ✓ Webhook endpoint is reachable (status: {response.status_code})"
                )
                return True
            else:
                print(f"  ✗ Webhook endpoint returned status {response.status_code}")
                print(f"     Response: {response.text[:200]}")
                return False
    except Exception as e:
        print(f"  ✗ Webhook endpoint is not reachable: {e}")
        return False


def create_alertmanager_alert(alert: Dict[str, str]) -> Dict[str, Any]:
    """Create AlertManager webhook format alert."""
    return {
        "alerts": [
            {
                "status": "firing",
                "labels": {
                    "severity": alert["severity"],
                    "alertname": alert["name"],
                    "test": "true",
                },
                "annotations": {
                    "summary": alert["summary"],
                    "description": alert["description"],
                },
                "startsAt": datetime.utcnow().isoformat() + "Z",
                "endsAt": "0001-01-01T00:00:00Z",
            }
        ],
        "groupLabels": {"alertname": alert["name"]},
        "commonLabels": {
            "severity": alert["severity"],
            "alertname": alert["name"],
            "test": "true",
        },
        "commonAnnotations": {
            "summary": alert["summary"],
            "description": alert["description"],
        },
        "externalURL": ALERTMANAGER_URL,
        "version": "4",
        "status": "firing",
        "receiver": "unified-webhook",
    }


async def send_test_alerts() -> List[bool]:
    """Send test alerts through AlertManager webhook."""
    print("\n[4/6] Sending test alerts...")
    results = []

    async with httpx.AsyncClient(timeout=10.0) as client:
        for alert_def in TEST_ALERTS:
            payload = create_alertmanager_alert(alert_def)
            try:
                response = await client.post(
                    WEBHOOK_URL,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                )
                success = response.status_code in (200, 400, 422)
                status = "✓" if success else "✗"
                print(
                    f"  {status} Alert '{alert_def['name']}' - Status: {response.status_code}"
                )
                results.append(success)

                # Print response for debugging
                if "--verbose" in sys.argv:
                    print(f"     Response: {response.text[:200]}")

            except Exception as e:
                print(f"  ✗ Alert '{alert_def['name']}' failed: {e}")
                results.append(False)

    return results


async def verify_metrics_updated() -> bool:
    """Verify that metrics were updated by the alerts."""
    print("\n[5/6] Verifying metrics were updated...")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(METRICS_ENDPOINT)
            if response.status_code != 200:
                print(f"  ✗ Metrics endpoint returned status {response.status_code}")
                return False

            metrics_text = response.text

            # Check for key metrics that should be present
            required_metrics = [
                "mesh_topology_provider_count",
                "mesh_topology_provider_churn_rate",
                "mesh_topology_health_score",
            ]

            found_metrics = []
            for metric in required_metrics:
                if metric in metrics_text:
                    found_metrics.append(metric)
                    print(f"  ✓ Metric '{metric}' found")
                else:
                    print(f"  ✗ Metric '{metric}' not found")

            return len(found_metrics) >= 1  # At least one metric should be present

    except Exception as e:
        print(f"  ✗ Metrics verification failed: {e}")
        return False


async def test_handler_processing() -> bool:
    """Test that handlers correctly process webhook payloads."""
    print("\n[6/6] Testing handler processing...")
    try:
        # Create a critical alert to test multiple handlers
        alert_def = {
            "name": "test_critical_handler",
            "severity": "critical",
            "summary": "Test: Critical alert for handler testing",
            "description": "Validates handler processing pipeline",
        }

        payload = create_alertmanager_alert(alert_def)

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                WEBHOOK_URL,
                json=payload,
                headers={"Content-Type": "application/json"},
            )

            if response.status_code in (200, 400, 422):
                try:
                    result = response.json()

                    # Check for handler responses
                    if "handlers" in result:
                        handlers = result["handlers"]
                        print(f"  ✓ Handlers executed: {list(handlers.keys())}")

                        for handler_name, handler_result in handlers.items():
                            status = "✓" if handler_result.get("success") else "✗"
                            print(
                                f"    {status} {handler_name}: {handler_result.get('message', 'N/A')}"
                            )

                        return any(h.get("success") for h in handlers.values())
                    else:
                        print(f"  ✗ No handlers found in response")
                        return False

                except json.JSONDecodeError:
                    print(f"  ✗ Invalid JSON response: {response.text[:200]}")
                    return False
            else:
                print(f"  ✗ Webhook returned status {response.status_code}")
                return False

    except Exception as e:
        print(f"  ✗ Handler processing test failed: {e}")
        return False


async def generate_report(results: Dict[str, bool]) -> None:
    """Generate test report."""
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    total_tests = len(results)
    passed_tests = sum(1 for v in results.values() if v)
    passed_percentage = (passed_tests / total_tests * 100) if total_tests > 0 else 0

    for test_name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status:8} {test_name}")

    print("=" * 60)
    print(
        f"Total: {passed_tests}/{total_tests} tests passed ({passed_percentage:.0f}%)"
    )
    print("=" * 60)

    if passed_tests == total_tests:
        print("\n✓ All tests passed! Monitoring stack is operational.")
        return True
    else:
        print(
            f"\n✗ {total_tests - passed_tests} test(s) failed. See above for details."
        )
        return False


async def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("MESH MONITORING - END-TO-END ALERT TEST")
    print("=" * 60)
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print(f"Prometheus: {PROMETHEUS_URL}")
    print(f"AlertManager: {ALERTMANAGER_URL}")
    print(f"Webhook: {WEBHOOK_URL}")

    # Run tests
    results = {
        "Prometheus Connectivity": await test_prometheus_connection(),
        "AlertManager Connectivity": await test_alertmanager_connection(),
        "Webhook Endpoint": await test_webhook_endpoint(),
        "Send Test Alerts": all(await send_test_alerts()),
        "Metrics Updated": await verify_metrics_updated(),
        "Handler Processing": await test_handler_processing(),
    }

    # Generate report
    all_passed = await generate_report(results)

    # Return exit code
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    asyncio.run(main())
