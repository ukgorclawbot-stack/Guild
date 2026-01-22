#!/usr/bin/env python3
"""
Test Unified MyFortress + AndroidApp Intelligence Integration

This script tests the complete unified intelligence system connecting:
- MyFortress (Home Automation Gateway)
- AndroidApp (Mansion Mobile App)
- AAS Shared Intelligence Service

Tests the full intelligence flow from mobile app through MyFortress to AAS hub.
"""

import asyncio
import json
import time
from datetime import datetime
from typing import Dict, Any, List
import aiohttp
import requests
from loguru import logger

# Test configuration
MYFORTRESS_URL = "http://localhost:8100"
AAS_HUB_URL = "http://localhost:8000"
ANDROID_EMULATOR_URL = "http://10.0.2.2:8100"  # Android emulator localhost


class UnifiedIntelligenceIntegrationTest:
    """Test suite for unified MyFortress + AndroidApp intelligence integration."""

    def __init__(self):
        """Initialize the test suite."""
        self.test_results = []
        self.start_time = time.time()

        logger.info(
            "🏠📱🧠 Starting Unified MyFortress + AndroidApp Intelligence Integration Test"
        )

    async def run_all_tests(self) -> Dict[str, Any]:
        """Run all integration tests."""
        try:
            # Test 1: MyFortress Intelligence API
            await self.test_myfortress_intelligence_api()

            # Test 2: AAS Hub Intelligence Service
            await self.test_aas_hub_intelligence_service()

            # Test 3: Intelligence Data Flow
            await self.test_intelligence_data_flow()

            # Test 4: Mobile Intelligence Sync
            await self.test_mobile_intelligence_sync()

            # Test 5: Intelligent Automation Execution
            await self.test_intelligent_automation_execution()

            # Test 6: Cross-Component Intelligence Sharing
            await self.test_cross_component_intelligence_sharing()

            # Test 7: AndroidApp Intelligence Integration
            await self.test_android_intelligence_integration()

            # Generate test report
            return self.generate_test_report()

        except Exception as e:
            logger.error(f"Test suite failed: {e}")
            self.add_test_result("Test Suite", False, f"Suite failed: {e}")
            return self.generate_test_report()

    async def test_myfortress_intelligence_api(self):
        """Test MyFortress intelligence API endpoints."""
        logger.info("🏠 Testing MyFortress Intelligence API...")

        try:
            async with aiohttp.ClientSession() as session:
                # Test intelligence dashboard
                async with session.get(
                    f"{MYFORTRESS_URL}/intelligence/dashboard"
                ) as response:
                    if response.status == 200:
                        dashboard_data = await response.json()
                        self.add_test_result(
                            "MyFortress Intelligence Dashboard",
                            True,
                            f"Dashboard loaded with {dashboard_data.get('data', {}).get('overview', {}).get('total_recommendations', 0)} recommendations",
                        )
                    else:
                        self.add_test_result(
                            "MyFortress Intelligence Dashboard",
                            False,
                            f"HTTP {response.status}",
                        )

                # Test context endpoint
                async with session.get(
                    f"{MYFORTRESS_URL}/intelligence/context"
                ) as response:
                    if response.status == 200:
                        context_data = await response.json()
                        self.add_test_result(
                            "MyFortress Intelligence Context",
                            True,
                            f"Context loaded with system health: {context_data.get('system_health', 'unknown')}",
                        )
                    else:
                        self.add_test_result(
                            "MyFortress Intelligence Context",
                            False,
                            f"HTTP {response.status}",
                        )

                # Test recommendations endpoint
                async with session.get(
                    f"{MYFORTRESS_URL}/intelligence/recommendations"
                ) as response:
                    if response.status == 200:
                        recommendations_data = await response.json()
                        recommendations = recommendations_data.get("data", {}).get(
                            "recommendations", []
                        )
                        self.add_test_result(
                            "MyFortress Smart Recommendations",
                            True,
                            f"Got {len(recommendations)} recommendations",
                        )
                    else:
                        self.add_test_result(
                            "MyFortress Smart Recommendations",
                            False,
                            f"HTTP {response.status}",
                        )

                # Test mobile sync endpoint
                async with session.get(
                    f"{MYFORTRESS_URL}/intelligence/mobile-sync"
                ) as response:
                    if response.status == 200:
                        mobile_data = await response.json()
                        quick_actions = mobile_data.get("quick_actions", [])
                        self.add_test_result(
                            "MyFortress Mobile Intelligence Sync",
                            True,
                            f"Mobile sync with {len(quick_actions)} quick actions",
                        )
                    else:
                        self.add_test_result(
                            "MyFortress Mobile Intelligence Sync",
                            False,
                            f"HTTP {response.status}",
                        )

                # Test health check
                async with session.get(
                    f"{MYFORTRESS_URL}/intelligence/health"
                ) as response:
                    if response.status == 200:
                        health_data = await response.json()
                        service_status = health_data.get(
                            "intelligence_service_status", "unknown"
                        )
                        self.add_test_result(
                            "MyFortress Intelligence Health",
                            True,
                            f"Intelligence service status: {service_status}",
                        )
                    else:
                        self.add_test_result(
                            "MyFortress Intelligence Health",
                            False,
                            f"HTTP {response.status}",
                        )

        except Exception as e:
            logger.error(f"MyFortress Intelligence API test failed: {e}")
            self.add_test_result("MyFortress Intelligence API", False, str(e))

    async def test_aas_hub_intelligence_service(self):
        """Test AAS Hub intelligence service connectivity."""
        logger.info("🧠 Testing AAS Hub Intelligence Service...")

        try:
            async with aiohttp.ClientSession() as session:
                # Test intelligence service health
                async with session.get(
                    f"{AAS_HUB_URL}/intelligence/health"
                ) as response:
                    if response.status == 200:
                        health_data = await response.json()
                        self.add_test_result(
                            "AAS Hub Intelligence Health",
                            True,
                            f"Service healthy: {health_data.get('service_status', 'unknown')}",
                        )
                    else:
                        self.add_test_result(
                            "AAS Hub Intelligence Health",
                            False,
                            f"HTTP {response.status}",
                        )

                # Test contextual intelligence
                async with session.get(
                    f"{AAS_HUB_URL}/intelligence/contextual"
                ) as response:
                    if response.status == 200:
                        context_data = await response.json()
                        self.add_test_result(
                            "AAS Hub Contextual Intelligence",
                            True,
                            f"Context data loaded with health score: {context_data.get('data', {}).get('health_score', 'unknown')}",
                        )
                    else:
                        self.add_test_result(
                            "AAS Hub Contextual Intelligence",
                            False,
                            f"HTTP {response.status}",
                        )

                # Test recommendations
                async with session.get(
                    f"{AAS_HUB_URL}/intelligence/recommendations"
                ) as response:
                    if response.status == 200:
                        recommendations_data = await response.json()
                        recommendations = recommendations_data.get("data", {}).get(
                            "general_recommendations", []
                        )
                        self.add_test_result(
                            "AAS Hub Recommendations",
                            True,
                            f"Got {len(recommendations)} recommendations from hub",
                        )
                    else:
                        self.add_test_result(
                            "AAS Hub Recommendations", False, f"HTTP {response.status}"
                        )

        except Exception as e:
            logger.error(f"AAS Hub Intelligence Service test failed: {e}")
            self.add_test_result("AAS Hub Intelligence Service", False, str(e))

    async def test_intelligence_data_flow(self):
        """Test intelligence data flow from AAS Hub through MyFortress to AndroidApp."""
        logger.info("🔄 Testing Intelligence Data Flow...")

        try:
            # Test the flow: AAS Hub -> MyFortress -> AndroidApp format
            async with aiohttp.ClientSession() as session:
                # Get data from AAS Hub
                async with session.get(
                    f"{AAS_HUB_URL}/intelligence/contextual"
                ) as response:
                    if response.status == 200:
                        hub_data = await response.json()
                        hub_health = hub_data.get("data", {}).get("health_score", 0)

                        # Get corresponding data from MyFortress
                        async with session.get(
                            f"{MYFORTRESS_URL}/intelligence/context"
                        ) as myfortress_response:
                            if myfortress_response.status == 200:
                                myfortress_data = await myfortress_response.json()
                                myfortress_health = myfortress_data.get(
                                    "system_health", 0
                                )

                                # Check if data flows correctly
                                health_diff = abs(hub_health - myfortress_health)
                                if health_diff < 0.1:  # Allow small differences
                                    self.add_test_result(
                                        "Intelligence Data Flow Consistency",
                                        True,
                                        f"Health scores match: Hub={hub_health:.2f}, MyFortress={myfortress_health:.2f}",
                                    )
                                else:
                                    self.add_test_result(
                                        "Intelligence Data Flow Consistency",
                                        False,
                                        f"Health scores differ: Hub={hub_health:.2f}, MyFortress={myfortress_health:.2f}",
                                    )
                            else:
                                self.add_test_result(
                                    "Intelligence Data Flow",
                                    False,
                                    "MyFortress context unavailable",
                                )
                    else:
                        self.add_test_result(
                            "Intelligence Data Flow",
                            False,
                            "AAS Hub context unavailable",
                        )

        except Exception as e:
            logger.error(f"Intelligence data flow test failed: {e}")
            self.add_test_result("Intelligence Data Flow", False, str(e))

    async def test_mobile_intelligence_sync(self):
        """Test mobile intelligence sync for AndroidApp."""
        logger.info("📱 Testing Mobile Intelligence Sync...")

        try:
            async with aiohttp.ClientSession() as session:
                # Test mobile sync endpoint
                async with session.get(
                    f"{MYFORTRESS_URL}/intelligence/mobile-sync"
                ) as response:
                    if response.status == 200:
                        mobile_data = await response.json()

                        # Validate mobile sync structure
                        required_fields = [
                            "quick_actions",
                            "critical_alerts",
                            "energy_status",
                            "security_status",
                            "system_health",
                        ]
                        missing_fields = [
                            field
                            for field in required_fields
                            if field not in mobile_data
                        ]

                        if not missing_fields:
                            quick_actions = mobile_data.get("quick_actions", [])
                            critical_alerts = mobile_data.get("critical_alerts", [])

                            self.add_test_result(
                                "Mobile Intelligence Sync Structure",
                                True,
                                f"All required fields present: {len(quick_actions)} actions, {len(critical_alerts)} alerts",
                            )

                            # Test mobile-optimized data format
                            if quick_actions:
                                first_action = quick_actions[0]
                                action_fields = [
                                    "id",
                                    "title",
                                    "description",
                                    "type",
                                    "priority",
                                ]
                                action_valid = all(
                                    field in first_action for field in action_fields
                                )

                                self.add_test_result(
                                    "Mobile Quick Actions Format",
                                    action_valid,
                                    f"Quick action format valid: {action_valid}",
                                )

                        else:
                            self.add_test_result(
                                "Mobile Intelligence Sync Structure",
                                False,
                                f"Missing fields: {missing_fields}",
                            )
                    else:
                        self.add_test_result(
                            "Mobile Intelligence Sync", False, f"HTTP {response.status}"
                        )

        except Exception as e:
            logger.error(f"Mobile intelligence sync test failed: {e}")
            self.add_test_result("Mobile Intelligence Sync", False, str(e))

    async def test_intelligent_automation_execution(self):
        """Test intelligent automation execution through MyFortress."""
        logger.info("⚡ Testing Intelligent Automation Execution...")

        try:
            async with aiohttp.ClientSession() as session:
                # Test automation execution endpoint
                automation_request = {
                    "automation_id": "test_automation",
                    "context": {
                        "source": "integration_test",
                        "priority": 0.5,
                        "test_mode": True,
                    },
                }

                async with session.post(
                    f"{MYFORTRESS_URL}/intelligence/automation/execute",
                    json=automation_request,
                ) as response:
                    if response.status == 200:
                        result = await response.json()

                        # Validate automation result structure
                        required_fields = [
                            "automation_id",
                            "status",
                            "execution_time",
                            "intelligence_applied",
                        ]
                        missing_fields = [
                            field for field in required_fields if field not in result
                        ]

                        if not missing_fields:
                            intelligence_applied = result.get(
                                "intelligence_applied", False
                            )
                            status = result.get("status", "unknown")

                            self.add_test_result(
                                "Intelligent Automation Execution",
                                True,
                                f"Automation executed: status={status}, intelligence_applied={intelligence_applied}",
                            )
                        else:
                            self.add_test_result(
                                "Intelligent Automation Execution",
                                False,
                                f"Missing result fields: {missing_fields}",
                            )
                    else:
                        self.add_test_result(
                            "Intelligent Automation Execution",
                            False,
                            f"HTTP {response.status}",
                        )

        except Exception as e:
            logger.error(f"Intelligent automation execution test failed: {e}")
            self.add_test_result("Intelligent Automation Execution", False, str(e))

    async def test_cross_component_intelligence_sharing(self):
        """Test intelligence sharing between AAS components."""
        logger.info("🤝 Testing Cross-Component Intelligence Sharing...")

        try:
            async with aiohttp.ClientSession() as session:
                # Test collaboration opportunities discovery
                async with session.get(
                    f"{MYFORTRESS_URL}/intelligence/collaboration"
                ) as response:
                    if response.status == 200:
                        collaboration_data = await response.json()
                        opportunities = collaboration_data.get("data", {}).get(
                            "opportunities", []
                        )

                        self.add_test_result(
                            "Cross-Component Collaboration Discovery",
                            True,
                            f"Found {len(opportunities)} collaboration opportunities",
                        )

                        # Test if MyFortress can discover other AAS components
                        component_types = set()
                        for opp in opportunities:
                            if "component" in opp:
                                component_types.add(opp["component"])

                        if component_types:
                            self.add_test_result(
                                "AAS Component Discovery",
                                True,
                                f"Discovered components: {', '.join(component_types)}",
                            )
                        else:
                            self.add_test_result(
                                "AAS Component Discovery",
                                False,
                                "No AAS components discovered",
                            )
                    else:
                        self.add_test_result(
                            "Cross-Component Intelligence Sharing",
                            False,
                            f"HTTP {response.status}",
                        )

        except Exception as e:
            logger.error(f"Cross-component intelligence sharing test failed: {e}")
            self.add_test_result("Cross-Component Intelligence Sharing", False, str(e))

    async def test_android_intelligence_integration(self):
        """Test AndroidApp intelligence integration points."""
        logger.info("📱 Testing AndroidApp Intelligence Integration...")

        try:
            # Test AndroidApp connection to MyFortress intelligence
            # This simulates what the AndroidApp IntelligenceService would do

            async with aiohttp.ClientSession() as session:
                # Test dashboard endpoint from Android perspective
                headers = {"User-Agent": "AAS-AndroidApp-Mansion"}

                async with session.get(
                    f"{ANDROID_EMULATOR_URL}/intelligence/dashboard", headers=headers
                ) as response:
                    if response.status == 200:
                        dashboard_data = await response.json()

                        # Validate Android-optimized dashboard structure
                        data = dashboard_data.get("data", {})
                        overview = data.get("overview", {})

                        android_fields = [
                            "total_recommendations",
                            "optimization_opportunities",
                            "potential_monthly_savings",
                        ]
                        android_valid = all(
                            field in overview for field in android_fields
                        )

                        self.add_test_result(
                            "AndroidApp Dashboard Integration",
                            android_valid,
                            f"Dashboard structure valid for Android: {android_valid}",
                        )
                    else:
                        self.add_test_result(
                            "AndroidApp Dashboard Integration",
                            False,
                            f"HTTP {response.status}",
                        )

                # Test mobile sync from Android perspective
                async with session.get(
                    f"{ANDROID_EMULATOR_URL}/intelligence/mobile-sync", headers=headers
                ) as response:
                    if response.status == 200:
                        mobile_data = await response.json()

                        # Check if data is optimized for mobile consumption
                        quick_actions = mobile_data.get("quick_actions", [])
                        critical_alerts = mobile_data.get("critical_alerts", [])

                        mobile_optimized = (
                            isinstance(quick_actions, list)
                            and isinstance(critical_alerts, list)
                            and "system_health" in mobile_data
                        )

                        self.add_test_result(
                            "AndroidApp Mobile Sync Integration",
                            mobile_optimized,
                            f"Mobile sync optimized: {len(quick_actions)} actions, {len(critical_alerts)} alerts",
                        )
                    else:
                        self.add_test_result(
                            "AndroidApp Mobile Sync Integration",
                            False,
                            f"HTTP {response.status}",
                        )

        except Exception as e:
            logger.error(f"AndroidApp intelligence integration test failed: {e}")
            self.add_test_result("AndroidApp Intelligence Integration", False, str(e))

    def add_test_result(self, test_name: str, success: bool, details: str):
        """Add a test result to the results list."""
        result = {
            "test_name": test_name,
            "success": success,
            "details": details,
            "timestamp": datetime.now().isoformat(),
        }
        self.test_results.append(result)

        status = "✅" if success else "❌"
        logger.info(f"{status} {test_name}: {details}")

    def generate_test_report(self) -> Dict[str, Any]:
        """Generate comprehensive test report."""
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results if result["success"])
        failed_tests = total_tests - passed_tests

        execution_time = time.time() - self.start_time

        report = {
            "test_suite": "Unified MyFortress + AndroidApp Intelligence Integration",
            "execution_time_seconds": round(execution_time, 2),
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_tests": total_tests,
                "passed": passed_tests,
                "failed": failed_tests,
                "success_rate": (
                    round((passed_tests / total_tests) * 100, 1)
                    if total_tests > 0
                    else 0
                ),
            },
            "test_results": self.test_results,
            "integration_status": {
                "myfortress_intelligence": any(
                    r["success"]
                    for r in self.test_results
                    if "MyFortress Intelligence" in r["test_name"]
                ),
                "aas_hub_connectivity": any(
                    r["success"]
                    for r in self.test_results
                    if "AAS Hub" in r["test_name"]
                ),
                "data_flow_integrity": any(
                    r["success"]
                    for r in self.test_results
                    if "Data Flow" in r["test_name"]
                ),
                "mobile_optimization": any(
                    r["success"]
                    for r in self.test_results
                    if "Mobile" in r["test_name"]
                ),
                "android_integration": any(
                    r["success"]
                    for r in self.test_results
                    if "AndroidApp" in r["test_name"]
                ),
            },
            "recommendations": self.generate_recommendations(),
        }

        return report

    def generate_recommendations(self) -> List[str]:
        """Generate recommendations based on test results."""
        recommendations = []

        failed_tests = [r for r in self.test_results if not r["success"]]

        if any("MyFortress Intelligence" in r["test_name"] for r in failed_tests):
            recommendations.append(
                "🏠 Check MyFortress intelligence service configuration and ensure it's properly connected to AAS Hub"
            )

        if any("AAS Hub" in r["test_name"] for r in failed_tests):
            recommendations.append(
                "🧠 Verify AAS Hub intelligence service is running and accessible"
            )

        if any("Data Flow" in r["test_name"] for r in failed_tests):
            recommendations.append(
                "🔄 Review intelligence data flow configuration between components"
            )

        if any("Mobile" in r["test_name"] for r in failed_tests):
            recommendations.append(
                "📱 Check mobile intelligence sync optimization and data formatting"
            )

        if any("AndroidApp" in r["test_name"] for r in failed_tests):
            recommendations.append(
                "📱 Verify AndroidApp intelligence integration and MyFortress connectivity"
            )

        if not recommendations:
            recommendations.append(
                "🎉 All intelligence integration tests passed! The unified system is working correctly."
            )

        return recommendations


async def main():
    """Run the unified intelligence integration test suite."""
    test_suite = UnifiedIntelligenceIntegrationTest()

    try:
        # Run all tests
        report = await test_suite.run_all_tests()

        # Print summary
        logger.info("=" * 80)
        logger.info(
            "🏠📱🧠 UNIFIED MYFORTRESS + ANDROIDAPP INTELLIGENCE INTEGRATION TEST REPORT"
        )
        logger.info("=" * 80)

        summary = report["summary"]
        logger.info(
            f"📊 Test Results: {summary['passed']}/{summary['total_tests']} passed ({summary['success_rate']}%)"
        )
        logger.info(f"⏱️  Execution Time: {report['execution_time_seconds']}s")

        # Print integration status
        logger.info("\n🔗 Integration Status:")
        for component, status in report["integration_status"].items():
            status_icon = "✅" if status else "❌"
            logger.info(f"  {status_icon} {component.replace('_', ' ').title()}")

        # Print recommendations
        if report["recommendations"]:
            logger.info("\n💡 Recommendations:")
            for rec in report["recommendations"]:
                logger.info(f"  {rec}")

        # Save detailed report
        report_file = (
            f"unified_intelligence_integration_test_report_{int(time.time())}.json"
        )
        with open(report_file, "w") as f:
            json.dump(report, f, indent=2)

        logger.info(f"\n📄 Detailed report saved to: {report_file}")

        # Exit with appropriate code
        if summary["failed"] == 0:
            logger.success(
                "🎉 All tests passed! Unified intelligence integration is working correctly."
            )
            return 0
        else:
            logger.error(
                f"❌ {summary['failed']} tests failed. Please review the recommendations above."
            )
            return 1

    except Exception as e:
        logger.error(f"Test suite execution failed: {e}")
        return 1


if __name__ == "__main__":
    import sys

    sys.exit(asyncio.run(main()))
