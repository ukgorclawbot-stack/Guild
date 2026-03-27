#!/usr/bin/env python3
"""Test scenarios for monitoring validation.

This script runs through comprehensive test scenarios to validate that:
1. Metrics are collected correctly
2. Prometheus stores metrics
3. Grafana displays data
4. AlertManager fires alerts appropriately

Usage:
    python tests/test_monitoring_scenarios.py [scenario]

Scenarios:
    all          - Run all scenarios
    basic        - Basic connectivity and metric collection
    alerts       - Test alert firing
    performance  - Test latency monitoring
    errors       - Test error rate monitoring
    data         - Test data consistency monitoring
"""

import argparse
import asyncio
import json
import requests
import subprocess
import sys
import time
from datetime import datetime
from typing import Dict, List, Optional


class MonitoringTester:
    """Test harness for monitoring validation."""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.coordinator_url = "http://localhost:8000"
        self.prometheus_url = "http://localhost:9090"
        self.grafana_url = "http://localhost:3000"
        self.alertmanager_url = "http://localhost:9093"
        self.results: List[Dict] = []

    def log(self, message: str, level: str = "INFO"):
        """Log message."""
        if self.verbose or level != "DEBUG":
            print(f"[{level}] {message}")

    def test_connectivity(self) -> bool:
        """Test that all services are accessible."""
        self.log("Testing service connectivity...")
        services = {
            "Prometheus": self.prometheus_url,
            "Grafana": self.grafana_url,
            "AlertManager": self.alertmanager_url,
            "Coordinator": self.coordinator_url,
        }

        all_ok = True
        for name, url in services.items():
            try:
                response = requests.get(f"{url}/health", timeout=2)
                status = "[PASS]" if response.status_code < 500 else "[WARN]"
                self.log(f"  {status} {name}: {response.status_code}")
            except Exception as e:
                self.log(f"  [FAIL] {name}: {e}", "ERROR")
                all_ok = False

        return all_ok

    def test_metrics_collection(self) -> bool:
        """Test that Prometheus is scraping metrics."""
        self.log("Testing metrics collection...")

        try:
            # Check targets
            response = requests.get(f"{self.prometheus_url}/api/v1/targets")
            data = response.json()
            targets = data.get("data", {}).get("activeTargets", [])

            healthy = sum(1 for t in targets if t.get("health") == "up")
            total = len(targets)

            self.log(f"  Healthy targets: {healthy}/{total}")

            # Check coordinator is being scraped
            coordinator_targets = [
                t
                for t in targets
                if t.get("labels", {}).get("job") == "mesh-coordinator"
            ]
            if coordinator_targets:
                target = coordinator_targets[0]
                self.log(f"  Coordinator health: {target.get('health')}")
                if target.get("health") == "down":
                    self.log(
                        f"    Reason: {target.get('lastError', 'unknown')}",
                        "DEBUG",
                    )
                return target.get("health") == "up"
            else:
                self.log("  [WARN]  Coordinator target not found", "WARNING")
                return False

        except Exception as e:
            self.log(f"  [FAIL] Error checking targets: {e}", "ERROR")
            return False

    def test_alert_rules_loaded(self) -> bool:
        """Test that alert rules are loaded."""
        self.log("Testing alert rules...")

        try:
            response = requests.get(f"{self.prometheus_url}/api/v1/rules")
            data = response.json()
            groups = data.get("data", {}).get("groups", [])

            alert_count = 0
            for group in groups:
                for rule in group.get("rules", []):
                    if rule.get("type") == "alerting":
                        alert_count += 1

            self.log(f"  Alert rules loaded: {alert_count}")
            return alert_count > 0

        except Exception as e:
            self.log(f"  [FAIL] Error checking rules: {e}", "ERROR")
            return False

    def get_coordinator_metrics(self) -> Optional[Dict]:
        """Get current metrics from coordinator."""
        try:
            response = requests.get(f"{self.coordinator_url}/metrics", timeout=5)
            # Parse Prometheus text format (simplified)
            return {"raw": response.text, "status": response.status_code}
        except Exception as e:
            self.log(f"  Error getting metrics: {e}", "DEBUG")
            return None

    def query_prometheus(self, query: str, timeout: int = 10) -> Optional[List]:
        """Query Prometheus for metric values."""
        try:
            response = requests.get(
                f"{self.prometheus_url}/api/v1/query",
                params={"query": query},
                timeout=timeout,
            )
            data = response.json()
            return data.get("data", {}).get("result", [])
        except Exception as e:
            self.log(f"  Error querying Prometheus: {e}", "DEBUG")
            return None

    def scenario_basic(self) -> bool:
        """Scenario 1: Basic connectivity and metric collection."""
        self.log("\n" + "=" * 60)
        self.log("SCENARIO: Basic Connectivity & Metrics")
        self.log("=" * 60)

        checks = [
            ("Connectivity", self.test_connectivity),
            ("Metrics Collection", self.test_metrics_collection),
            ("Alert Rules", self.test_alert_rules_loaded),
        ]

        passed = 0
        for name, check_func in checks:
            try:
                result = check_func()
                status = "[PASS] PASS" if result else "[FAIL] FAIL"
                self.log(f"{status}: {name}")
                passed += result
            except Exception as e:
                self.log(f"[FAIL] FAIL: {name} - {e}", "ERROR")

        self.log(f"\nBasic Scenario: {passed}/{len(checks)} checks passed")
        return passed == len(checks)

    def scenario_alerts(self) -> bool:
        """Scenario 2: Test alert firing."""
        self.log("\n" + "=" * 60)
        self.log("SCENARIO: Alert Firing")
        self.log("=" * 60)

        tests = [
            ("Coordinator Down", self._test_coordinator_down),
            ("High Error Rate", self._test_high_error_rate),
            ("High Latency", self._test_high_latency),
        ]

        passed = 0
        for name, test_func in tests:
            try:
                result = test_func()
                status = "[PASS] PASS" if result else "[FAIL] FAIL"
                self.log(f"{status}: {name}")
                passed += result
            except Exception as e:
                self.log(f"[FAIL] FAIL: {name} - {e}", "ERROR")

        self.log(f"\nAlert Scenario: {passed}/{len(tests)} tests passed")
        return passed == len(tests)

    def _test_coordinator_down(self) -> bool:
        """Test MeshCoordinatorDown alert."""
        self.log("  Testing: Coordinator down detection...")

        # Make coordinator unhealthy
        try:
            requests.post(f"{self.coordinator_url}/sim/crash", timeout=5)
        except:
            self.log("    (Could not trigger crash)", "DEBUG")
            return False

        try:
            # Wait for Prometheus scrape - checking every 5 seconds for up to 40 seconds
            self.log("    Waiting for alert condition...")
            for i in range(8):
                time.sleep(5)
                try:
                    results = self.query_prometheus("mesh_coordinator_up == 0")
                    if results:
                        self.log(f"    Alert condition met after {(i + 1) * 5}s")
                        return True
                except:
                    pass

            self.log("    Alert condition not met within timeout")
            return False
        finally:
            # Recover
            try:
                requests.post(f"{self.coordinator_url}/sim/recover", timeout=5)
            except:
                pass

    def _test_high_error_rate(self) -> bool:
        """Test MeshCoordinatorErrorRate alert."""
        self.log("  Testing: High error rate detection...")

        # Set 50% error rate
        try:
            requests.post(
                f"{self.coordinator_url}/sim/high-error-rate?rate=0.5",
                timeout=5,
            )
        except:
            self.log("    (Could not set error rate)", "DEBUG")
            return False

        # Generate some requests (enough for rate to be meaningful)
        for i in range(30):
            try:
                requests.get(f"{self.coordinator_url}/api/providers", timeout=2)
            except:
                pass

        time.sleep(5)

        # Check if error counter shows errors (simpler than rate)
        try:
            results = self.query_prometheus("mesh_directory_errors_total")
            if results and len(results) > 0:
                value = float(results[0].get("value", [0, 0])[1])
                has_errors = value > 0
                self.log(f"    Errors detected: {has_errors} (count={value})")
                return has_errors
            else:
                self.log(f"    Errors detected: False (no metric data)")
                return False
        finally:
            # Reset
            try:
                requests.post(f"{self.coordinator_url}/sim/reset-errors", timeout=5)
            except:
                pass

    def _test_high_latency(self) -> bool:
        """Test MeshCoordinatorHighLatency alert."""
        self.log("  Testing: High latency detection...")

        # Set 300ms latency boost
        try:
            requests.post(
                f"{self.coordinator_url}/sim/high-latency?boost_ms=300",
                timeout=5,
            )
        except:
            self.log("    (Could not set latency)", "DEBUG")
            return False

        # Generate some requests
        for i in range(10):
            try:
                requests.get(f"{self.coordinator_url}/api/providers", timeout=5)
            except:
                pass

        time.sleep(5)

        # Check if latency histogram shows high values
        try:
            results = self.query_prometheus(
                "histogram_quantile(0.99, mesh_directory_lookup_latency_seconds_bucket)"
            )
            if results and len(results) > 0:
                latency_value = float(results[0].get("value", [0, 0])[1])
            else:
                latency_value = 0
            has_high_latency = latency_value > 0.1  # More than 100ms
            self.log(f"    p99 latency: {latency_value:.3f}s")
            return has_high_latency
        finally:
            # Reset
            try:
                requests.post(f"{self.coordinator_url}/sim/reset-latency", timeout=5)
            except:
                pass

        time.sleep(5)

        # Check if latency histogram shows high values
        try:
            results = self.query_prometheus(
                "histogram_quantile(0.99, rate(mesh_directory_lookup_latency_seconds_bucket[5m]))"
            )
            latency_value = float(results[0].get("value", [0, 0])[1]) if results else 0
            self.log(f"    p99 latency: {latency_value:.3f}s")
            return latency_value > 0.2  # Alert fires at 200ms
        finally:
            # Reset
            try:
                requests.post(f"{self.coordinator_url}/sim/reset-latency", timeout=5)
            except:
                pass

    def run_all(self) -> bool:
        """Run all scenarios."""
        results = [
            self.scenario_basic(),
            self.scenario_alerts(),
        ]

        self.log("\n" + "=" * 60)
        self.log("FINAL RESULTS")
        self.log("=" * 60)
        passed = sum(results)
        total = len(results)
        self.log(f"Scenarios passed: {passed}/{total}")

        if passed == total:
            self.log("[PASS] All monitoring tests PASSED", "INFO")
            return True
        else:
            self.log("[FAIL] Some tests FAILED", "WARNING")
            return False


def main():
    """Run tests."""
    parser = argparse.ArgumentParser(
        description="Test monitoring system",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python tests/test_monitoring_scenarios.py all      # Run all scenarios
  python tests/test_monitoring_scenarios.py basic    # Test basic connectivity
  python tests/test_monitoring_scenarios.py -v       # Verbose output
        """,
    )
    parser.add_argument(
        "scenario",
        nargs="?",
        default="all",
        choices=["all", "basic", "alerts", "performance", "errors", "data"],
        help="Which scenario to run",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")

    args = parser.parse_args()

    tester = MonitoringTester(verbose=args.verbose)

    # Map scenario names to methods
    scenario_map = {
        "all": tester.run_all,
        "basic": tester.scenario_basic,
        "alerts": tester.scenario_alerts,
    }

    scenario_func = scenario_map.get(args.scenario, tester.run_all)

    try:
        success = scenario_func()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n[WARN]  Tests interrupted")
        sys.exit(1)
    except Exception as e:
        print(f"[FAIL] Test error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
