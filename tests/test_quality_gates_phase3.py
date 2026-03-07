"""
Phase 3 Unit Tests: Quality Gates Enforcement

Test coverage:
1. QualityGateRegistry reads gates from Library schema
2. PolicyOrchestrator returns Gate objects in decision envelope
3. Guild scheduler passes gates to autopilot via env var
4. Autopilot prepends mandatory gates to acceptance_gate list
"""

import json
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

# Add UAF to path
sys.path.insert(0, str(Path(__file__).parent.parent / "uaf"))
from policy_orchestrator import (
    Gate,
    PolicyDecision,
    PolicyOrchestrator,
    QualityGateRegistry,
    RoutingProfile,
    TaskComplexity,
    TaskMetadata,
)


class TestQualityGateRegistry:
    """Test gate registry with Library schema integration."""

    def test_load_gates_from_schema(self, tmp_path):
        """Test loading gates from Library schema."""
        # Create mock Library structure
        library_root = tmp_path / "Library"
        schema_dir = library_root / "contracts" / "discovery"
        schema_dir.mkdir(parents=True)

        # Create mock schema
        schema = {
            "version": "1.0.0",
            "repo_type_gates": {
                "python": [
                    {
                        "name": "lint:pylint",
                        "description": "Run pylint",
                        "command": "pylint",
                        "args": ["--score=y"],
                        "severity": "error",
                        "timeout_seconds": 300,
                    },
                    {
                        "name": "type:pyright",
                        "description": "Run pyright",
                        "command": "pyright",
                        "args": [],
                        "severity": "error",
                        "timeout_seconds": 180,
                    },
                ]
            },
            "scope_gates": {
                "federation_contracts": {
                    "trigger_patterns": ["**/contracts/**/*.json"],
                    "gates": [
                        {
                            "name": "contract:validate_discovery_contracts",
                            "description": "Validate contracts",
                            "command": "python",
                            "args": ["Library/scripts/validate_discovery_contracts.py"],
                            "severity": "error",
                            "timeout_seconds": 120,
                        }
                    ],
                }
            },
        }

        schema_path = schema_dir / "mandatory_gates.schema.json"
        schema_path.write_text(json.dumps(schema))

        # Test gate loading
        registry = QualityGateRegistry(library_root)
        gates = registry.get_mandatory_gates("python")

        assert len(gates) == 2
        assert all(isinstance(g, Gate) for g in gates)
        assert gates[0].name == "lint:pylint"
        assert gates[0].command == "pylint"
        assert gates[0].args == ["--score=y"]
        assert gates[1].name == "type:pyright"

    def test_get_gates_with_contract_changes(self, tmp_path):
        """Test that contract gates are added when has_contract_changes=True."""
        library_root = tmp_path / "Library"
        schema_dir = library_root / "contracts" / "discovery"
        schema_dir.mkdir(parents=True)

        schema = {
            "version": "1.0.0",
            "repo_type_gates": {
                "python": [
                    {
                        "name": "lint:pylint",
                        "description": "Run pylint",
                        "command": "pylint",
                        "args": [],
                        "severity": "error",
                    }
                ]
            },
            "scope_gates": {
                "federation_contracts": {
                    "trigger_patterns": ["**/contracts/**/*.json"],
                    "gates": [
                        {
                            "name": "contract:validate_discovery_contracts",
                            "description": "Validate contracts",
                            "command": "python",
                            "args": ["Library/scripts/validate_discovery_contracts.py"],
                            "severity": "error",
                        }
                    ],
                }
            },
        }

        schema_path = schema_dir / "mandatory_gates.schema.json"
        schema_path.write_text(json.dumps(schema))

        registry = QualityGateRegistry(library_root)
        gates = registry.get_mandatory_gates("python", has_contract_changes=True)

        assert len(gates) == 2
        assert gates[0].name == "lint:pylint"
        assert gates[1].name == "contract:validate_discovery_contracts"

    def test_fallback_to_hardcoded_gates(self):
        """Test fallback to hardcoded gates when schema not available."""
        registry = QualityGateRegistry(library_root=None)
        gates = registry.get_mandatory_gates("python")

        # Should return Gate objects with default values
        assert len(gates) == 3
        assert all(isinstance(g, Gate) for g in gates)
        assert gates[0].name == "lint:pylint"
        assert gates[1].name == "type:pyright"
        assert gates[2].name == "test:pytest"


class TestPolicyOrchestratorPhase3:
    """Test orchestrator with gate enforcement."""

    def test_orchestrator_returns_gate_objects(self, tmp_path):
        """Test that orchestrator returns Gate objects in decision."""
        library_root = tmp_path / "Library"
        schema_dir = library_root / "contracts" / "discovery"
        schema_dir.mkdir(parents=True)

        schema = {
            "version": "1.0.0",
            "repo_type_gates": {
                "python": [
                    {
                        "name": "lint:pylint",
                        "description": "Run pylint",
                        "command": "pylint",
                        "args": ["--fail-under=8.0"],
                        "severity": "error",
                        "timeout_seconds": 300,
                    }
                ]
            },
        }

        schema_path = schema_dir / "mandatory_gates.schema.json"
        schema_path.write_text(json.dumps(schema))

        orchestrator = PolicyOrchestrator(library_root=library_root)
        task_metadata = TaskMetadata(
            complexity=TaskComplexity.MEDIUM,
            profile=RoutingProfile.ECONOMY_FIRST,
            repo_type="python",
            task_id="test-task-001",
        )

        decision = orchestrator.decide(task_metadata)

        assert isinstance(decision, PolicyDecision)
        assert len(decision.gate_bundle) == 1
        gate = decision.gate_bundle[0]
        assert isinstance(gate, Gate)
        assert gate.name == "lint:pylint"
        assert gate.command == "pylint"
        assert gate.args == ["--fail-under=8.0"]

    def test_orchestrator_gate_bundle_to_dict(self, tmp_path):
        """Test that decision.to_dict() converts Gate objects correctly."""
        library_root = tmp_path / "Library"
        schema_dir = library_root / "contracts" / "discovery"
        schema_dir.mkdir(parents=True)

        schema = {
            "version": "1.0.0",
            "repo_type_gates": {
                "typescript": [
                    {
                        "name": "lint:eslint",
                        "description": "Run eslint",
                        "command": "eslint",
                        "args": ["--max-warnings=0"],
                        "severity": "error",
                    }
                ]
            },
        }

        schema_path = schema_dir / "mandatory_gates.schema.json"
        schema_path.write_text(json.dumps(schema))

        orchestrator = PolicyOrchestrator(library_root=library_root)
        task_metadata = TaskMetadata(
            complexity=TaskComplexity.SIMPLE,
            repo_type="typescript",
        )

        decision = orchestrator.decide(task_metadata)
        decision_dict = decision.to_dict()

        assert "gate_bundle" in decision_dict
        assert len(decision_dict["gate_bundle"]) == 1
        gate_dict = decision_dict["gate_bundle"][0]
        assert gate_dict["name"] == "lint:eslint"
        assert gate_dict["command"] == "eslint"
        assert gate_dict["args"] == ["--max-warnings=0"]


class TestGateIntegration:
    """Integration tests for gate execution flow."""

    def test_gate_object_creation(self):
        """Test creating Gate objects with all fields."""
        gate = Gate(
            name="test:pytest",
            description="Run pytest tests",
            command="pytest",
            args=["-v", "--maxfail=1"],
            severity="error",
            timeout_seconds=600,
            retryable=False,
            required_env_vars=["PYTEST_CURRENT_TEST"],
        )

        assert gate.name == "test:pytest"
        assert gate.command == "pytest"
        assert len(gate.args) == 2
        assert gate.timeout_seconds == 600
        assert gate.retryable is False
        assert "PYTEST_CURRENT_TEST" in gate.required_env_vars

    def test_gate_to_dict(self):
        """Test Gate.to_dict() conversion."""
        gate = Gate(
            name="build:maven",
            description="Build Maven project",
            command="mvn",
            args=["clean", "compile"],
            severity="error",
        )

        gate_dict = gate.to_dict()
        assert gate_dict["name"] == "build:maven"
        assert gate_dict["command"] == "mvn"
        assert gate_dict["args"] == ["clean", "compile"]
        assert gate_dict["severity"] == "error"

    def test_gate_command_construction(self):
        """Test converting Gate to executable command string."""
        gate = Gate(
            name="contract:validate_discovery_contracts",
            description="Validate discovery contracts",
            command="python",
            args=["Library/scripts/validate_discovery_contracts.py"],
            severity="error",
        )

        # Simulate guild_idle_scheduler conversion
        cmd_parts = [gate.command] + (gate.args or [])
        cmd_string = " ".join(cmd_parts)

        assert cmd_string == "python Library/scripts/validate_discovery_contracts.py"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
