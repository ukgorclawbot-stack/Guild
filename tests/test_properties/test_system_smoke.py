"""Smoke tests for safety, integration, and system orchestration."""

import asyncio

from meta_learning.safety import UltimateSafetyGuardian
from meta_learning.integration import AASIntegrationOrchestrator
from meta_learning.system import UltimateSystemOrchestrator
from meta_learning.core.engine import MetaLearningEngine


def test_safety_guardian_basic_status():
    guardian = UltimateSafetyGuardian()
    guardian.initialize()
    status = asyncio.run(guardian.get_safety_status())
    assert "safety_state" in status
    assert "safety_metrics" in status


def test_aas_integration_basic_status():
    orchestrator = AASIntegrationOrchestrator({"auto_discovery_enabled": False})
    orchestrator.initialize()
    status = asyncio.run(orchestrator.get_integration_status())
    assert "ecosystem_state" in status
    assert "integration_metrics" in status


def test_system_orchestrator_cycle():
    engine = MetaLearningEngine(
        {"recursive_optimizer": {"enable_autonomous_evolution": False}}
    )
    engine.initialize()
    orchestrator = engine.system_orchestrator
    status = asyncio.run(orchestrator.execute_complete_system_cycle())
    assert "cycle_timestamp" in status
    assert "health_report" in status
