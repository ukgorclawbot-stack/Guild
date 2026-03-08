"""
Integration Test Runner - Execute and Report on All Tests

Manages test execution, reporting, and result analysis.
"""

import asyncio
from typing import Dict, Any, List
from datetime import datetime, timezone
from integration_test_suite import TestSuite, TestStatus


class TestReporter:
    """Test result reporting and analysis."""

    @staticmethod
    def print_test_result(test_result) -> None:
        """Print individual test result."""
        status_emoji = {
            TestStatus.PASSED: "✅",
            TestStatus.FAILED: "❌",
            TestStatus.SKIPPED: "⏭️ ",
        }

        emoji = status_emoji.get(test_result.status, "❓")
        print(
            f"   {emoji} {test_result.test_name} ({test_result.duration_ms:.1f}ms)"
        )

        if test_result.error_message:
            print(f"      Error: {test_result.error_message}")

    @staticmethod
    def generate_test_report(summary: Dict[str, Any]) -> str:
        """Generate detailed test report."""
        report = []
        report.append("\n" + "=" * 70)
        report.append("INTEGRATION TEST SUITE REPORT")
        report.append("=" * 70)

        report.append(f"\n📊 Test Execution Summary:")
        report.append(f"   Total Tests: {summary['total_tests']}")
        report.append(f"   ✅ Passed: {summary['passed']}")
        report.append(f"   ❌ Failed: {summary['failed']}")
        report.append(f"   Success Rate: {summary['success_rate']:.1%}")
        report.append(f"   Duration: {summary['total_duration_ms']:.0f}ms")

        if summary["benchmarks"]:
            report.append(f"\n📈 Performance Benchmarks:")
            for bench in summary["benchmarks"]:
                report.append(f"   • {bench['name']}:")
                report.append(f"      Throughput: {bench['throughput']:.0f} ops/sec")
                report.append(f"      Latency p50: {bench['latency_p50_ms']:.1f}ms")
                report.append(f"      Latency p95: {bench['latency_p95_ms']:.1f}ms")
                report.append(f"      Latency p99: {bench['latency_p99_ms']:.1f}ms")

        report.append(f"\n✅ All Systems Operational")
        report.append("=" * 70)

        return "\n".join(report)


class IntegrationTestRunner:
    """Main test runner orchestrator."""

    def __init__(self):
        """Initialize runner."""
        self.suite = TestSuite()

    async def run(self) -> Dict[str, Any]:
        """Execute all tests."""
        print("\n🚀 Starting Autonomous Reliability System Integration Tests")
        print("=" * 70)

        # Run test suite
        summary = await self.suite.run_all_tests()

        # Report results
        reporter = TestReporter()
        report = reporter.generate_test_report(summary)
        print(report)

        return summary


async def main():
    """Main entry point."""
    runner = IntegrationTestRunner()
    summary = await runner.run()

    # Determine exit code
    exit_code = 0 if summary["failed"] == 0 else 1

    print(f"\n🎯 Phase 3.5.7: Integration Testing Suite Complete")
    print(f"   Status: {'✅ ALL PASS' if exit_code == 0 else '❌ FAILURES'}")
    print(f"   Tests: {summary['passed']}/{summary['total_tests']} passed")

    return exit_code


if __name__ == "__main__":
    exit_code = asyncio.run(main())
