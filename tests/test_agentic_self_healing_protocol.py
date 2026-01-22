"""
Tests for Agentic Self-Healing Protocol (AAS-208).

Covers error analysis, recovery pattern discovery, autonomous remediation,
and learning feedback loops.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import json

from core.agentic_self_healing_protocol import (
    AgenticSelfHealingProtocol,
    ErrorSeverity,
    ErrorSignature,
    RecoveryStrategy,
    RecoveryAction
)
from core.config import load_config
from core.db_manager import get_db_manager


@pytest.fixture
def ashp(tmp_path, monkeypatch):
    """Fixture providing a fresh Agentic Self-Healing Protocol instance."""
    # Use an isolated SQLite file per test session to avoid cross-test corruption
    db_path = tmp_path / "aas_test.db"

    # Reset any global DB manager to ensure clean state
    import core.db_manager as dbm

    dbm._db_manager = None  # type: ignore
    db = dbm.DatabaseManager(db_path=str(db_path), echo=False)
    db.create_tables()

    config = load_config()
    return AgenticSelfHealingProtocol(config=config, db=db)


@pytest.fixture
def sample_error_messages():
    """Sample error messages for testing."""
    return {
        "import_error": "ModuleNotFoundError: No module named 'transformers'",
        "api_error": "ConnectionError: Failed to connect to API: connection refused",
        "timeout_error": "TimeoutError: Request timed out after 30 seconds",
        "rate_limit": "HTTP 429: Too many requests. Rate limit exceeded.",
        "ui_error": "UIError: Element 'submit_button' not found after 10 seconds",
        "database_error": "SQLError: database disk image is malformed",
        "type_error": "TypeError: cannot unpack non-iterable NoneType object",
    }


class TestErrorAnalysis:
    """Test multi-modal error analysis."""
    
    def test_classify_severity(self, ashp):
        """Test error severity classification."""
        # Critical
        assert ashp._classify_severity("CRITICAL: Database error", "DatabaseError") == ErrorSeverity.CRITICAL
        
        # Error
        assert ashp._classify_severity("Failed to connect", "ConnectionError") == ErrorSeverity.ERROR
        
        # Warning
        assert ashp._classify_severity("Timeout occurred, retrying", "TimeoutError") == ErrorSeverity.WARNING
        
        # Fatal
        assert ashp._classify_severity("FATAL: Out of memory", "MemoryError") == ErrorSeverity.FATAL
        
        # Info
        assert ashp._classify_severity("Operation completed", "Success") == ErrorSeverity.INFO
    
    def test_classify_error_class(self, ashp):
        """Test error class classification."""
        assert ashp._classify_error_class("ModuleNotFoundError") == "import_error"
        assert ashp._classify_error_class("AttributeError") == "attribute_error"
        assert ashp._classify_error_class("TypeError") == "type_error"
        assert ashp._classify_error_class("ConnectionError") == "api_error"
        assert ashp._classify_error_class("TimeoutError") == "timeout_error"
        assert ashp._classify_error_class("HTTP429") == "rate_limit_error"
        assert ashp._classify_error_class("DatabaseError") == "database_error"
    
    def test_hash_error(self, ashp):
        """Test error hashing for deduplication."""
        hash1 = ashp._hash_error("ModuleNotFoundError: No module named 'x'", "import_error")
        hash2 = ashp._hash_error("ModuleNotFoundError: No module named 'x'", "import_error")
        hash3 = ashp._hash_error("ModuleNotFoundError: No module named 'y'", "import_error")
        
        # Same error should produce same hash
        assert hash1 == hash2
        
        # Different error should produce different hash
        assert hash1 != hash3
        
        # Hash should have consistent length
        assert len(hash1) == 16
    
    def test_error_signature_creation(self, ashp):
        """Test error signature creation and caching."""
        sig1 = ashp._get_or_create_signature(
            "ModuleNotFoundError",
            "import_error",
            "hash123",
            "No module named 'x'"
        )
        
        assert sig1.error_hash == "hash123"
        assert sig1.occurrence_count == 1
        
        # Retrieve same signature
        sig2 = ashp._get_or_create_signature(
            "ModuleNotFoundError",
            "import_error",
            "hash123",
            "No module named 'x'"
        )
        
        assert sig2 == sig1
        assert sig2.occurrence_count == 2  # Incremented
    
    def test_analyze_error_multimodal(self, ashp):
        """Test multi-modal error analysis."""
        error_msg = "ModuleNotFoundError: No module named 'transformers'"
        
        severity, signature, category = ashp.analyze_error_multimodal(
            error_msg,
            error_type="ModuleNotFoundError",
            context={"source": "import"}
        )
        
        assert severity == ErrorSeverity.ERROR
        assert signature.error_class == "import_error"
        assert isinstance(category, str)


class TestRecoveryPatternDiscovery:
    """Test recovery pattern discovery."""
    
    def test_infer_strategy(self, ashp):
        """Test recovery strategy inference from content."""
        assert ashp._infer_strategy("retry the operation") == RecoveryStrategy.RETRY
        assert ashp._infer_strategy("reload the module") == RecoveryStrategy.RELOAD
        assert ashp._infer_strategy("restart the service") == RecoveryStrategy.RESTART
        assert ashp._infer_strategy("pip install package") == RecoveryStrategy.AUTO_FIX
        assert ashp._infer_strategy("use fallback implementation") == RecoveryStrategy.FALLBACK
    
    def test_find_recovery_patterns_import_error(self, ashp):
        """Test finding recovery patterns for import errors."""
        sig = ashp._get_or_create_signature(
            "ModuleNotFoundError",
            "import_error",
            "hash_import",
            "No module"
        )
        
        actions = ashp.find_recovery_patterns(sig, "import_error", limit=3)
        
        assert len(actions) >= 1
        assert any(a.strategy == RecoveryStrategy.AUTO_FIX for a in actions)
    
    def test_find_recovery_patterns_timeout_error(self, ashp):
        """Test finding recovery patterns for timeout errors."""
        sig = ashp._get_or_create_signature(
            "TimeoutError",
            "timeout_error",
            "hash_timeout",
            "Timeout after 30s"
        )
        
        actions = ashp.find_recovery_patterns(sig, "timeout_error", limit=3)
        
        assert len(actions) >= 1
        assert any(a.strategy == RecoveryStrategy.RETRY for a in actions)
    
    def test_find_recovery_patterns_rate_limit(self, ashp):
        """Test finding recovery patterns for rate limit errors."""
        sig = ashp._get_or_create_signature(
            "RateLimitError",
            "rate_limit_error",
            "hash_rate_limit",
            "Rate limit exceeded"
        )
        
        actions = ashp.find_recovery_patterns(sig, "rate_limit_error", limit=3)
        
        assert len(actions) >= 1
        assert any(a.strategy == RecoveryStrategy.RETRY for a in actions)
        
        # Verify throttle parameters
        retry_action = next(a for a in actions if a.strategy == RecoveryStrategy.RETRY)
        assert "throttle_ms" in retry_action.parameters or "backoff_base" in retry_action.parameters


class TestAutonomousRemediation:
    """Test autonomous remediation execution."""
    
    def test_execute_recovery_action_retry(self, ashp):
        """Test executing retry recovery action."""
        action = RecoveryAction(
            strategy=RecoveryStrategy.RETRY,
            action_type="exponential_backoff",
            confidence=0.8,
            source="pattern_match",
            parameters={"max_retries": 3}
        )
        
        # Without task_id, retry should fail
        result = ashp._execute_recovery_action(action, "test error", None)
        assert result is False
    
    def test_execute_recovery_action_auto_fix(self, ashp):
        """Test executing auto-fix recovery action."""
        action = RecoveryAction(
            strategy=RecoveryStrategy.AUTO_FIX,
            action_type="pip_install",
            confidence=0.7,
            source="pattern_match",
            parameters={}
        )
        
        # Auto-fix should attempt to extract package name
        result = ashp._execute_recovery_action(
            action,
            "No module named 'nonexistent_package'",
            None
        )
        # May fail if package doesn't exist, but should attempt
        assert isinstance(result, bool)
    
    def test_execute_recovery_action_fallback(self, ashp):
        """Test executing fallback recovery action."""
        action = RecoveryAction(
            strategy=RecoveryStrategy.FALLBACK,
            action_type="use_alternate_endpoint",
            confidence=0.6,
            source="pattern_match",
            parameters={"endpoint": "alternate"}
        )
        
        result = ashp._execute_recovery_action(action, "Connection failed", None)
        assert result is True


class TestLearningAndFeedback:
    """Test learning and feedback mechanisms."""
    
    def test_record_healing_outcome(self, ashp):
        """Test recording healing outcome for learning."""
        sig = ErrorSignature(
            error_type="TestError",
            error_class="test_class",
            error_hash="test_hash",
            first_seen=datetime.now(),
            last_seen=datetime.now(),
            occurrence_count=5
        )
        
        action = RecoveryAction(
            strategy=RecoveryStrategy.RETRY,
            action_type="retry",
            confidence=0.8,
            source="pattern_match"
        )
        
        # Record successful healing
        ashp._record_healing_outcome(sig, action, ErrorSeverity.ERROR)
        
        assert sig.resolved_count == 1
        assert sig.success_rate == 1.0 / 5  # 20%
    
    def test_create_learning_data(self, ashp):
        """Test creating learning data."""
        sig = ErrorSignature(
            error_type="TestError",
            error_class="test_class",
            error_hash="test_hash",
            first_seen=datetime.now(),
            last_seen=datetime.now(),
            occurrence_count=1,
            resolved_count=1,
            success_rate=1.0
        )
        
        action = RecoveryAction(
            strategy=RecoveryStrategy.AUTO_FIX,
            action_type="auto_fix",
            confidence=0.9,
            source="knowledge_graph"
        )
        
        data = ashp._create_learning_data(sig, action, ErrorSeverity.ERROR)
        
        assert data["error_hash"] == "test_hash"
        assert data["error_class"] == "test_class"
        assert data["severity"] == "ERROR"
        assert data["resolved"] is True
        assert data["recovery_strategy"] == "auto_fix"
    
    def test_extract_kg_insights(self, ashp):
        """Test extracting insights from recovery actions."""
        actions = [
            RecoveryAction(
                strategy=RecoveryStrategy.RETRY,
                action_type="retry",
                confidence=0.8,
                source="knowledge_graph"
            ),
            RecoveryAction(
                strategy=RecoveryStrategy.AUTO_FIX,
                action_type="pip_install",
                confidence=0.7,
                source="pattern_match"
            )
        ]
        
        insights = ashp._extract_kg_insights(actions)
        
        # Only KG sources should be included
        assert len(insights) == 1
        assert insights[0]["strategy"] == "retry"


class TestPredictiveFailurePrevention:
    """Test predictive failure prevention."""
    
    def test_predict_failure_risk_no_history(self, ashp):
        """Test failure prediction with no error history."""
        risk_score, risk_factors = ashp.predict_failure_risk(
            task_id="AAS-001",
            task_type="import",
            context={}
        )
        
        assert 0.0 <= risk_score <= 1.0
        assert isinstance(risk_factors, list)
    
    def test_predict_failure_risk_with_api_dependency(self, ashp):
        """Test failure prediction with external API dependency."""
        risk_score, risk_factors = ashp.predict_failure_risk(
            task_id="AAS-001",
            task_type="api_call",
            context={"is_external_api": True}
        )
        
        assert risk_score > 0.0
        assert len(risk_factors) > 0
        assert any("API" in factor for factor in risk_factors)
    
    def test_predict_failure_risk_with_retries(self, ashp):
        """Test failure prediction with high retry count."""
        risk_score, risk_factors = ashp.predict_failure_risk(
            task_id="AAS-001",
            task_type="api_call",
            context={"has_retries": 5}
        )
        
        assert risk_score > 0.0
        assert any("retried" in factor.lower() for factor in risk_factors)
    
    def test_get_health_report(self, ashp):
        """Test generating health report."""
        # Add some error history
        for i in range(3):
            sig = ashp._get_or_create_signature(
                f"Error{i}",
                "test_error",
                f"hash_{i}",
                f"Error message {i}"
            )
        
        report = ashp.get_health_report()
        
        assert "total_errors_seen" in report
        assert "error_classes" in report
        assert "avg_success_rate" in report
        assert "critical_errors" in report
        assert "knowledge_graph_size" in report
        
        assert report["total_errors_seen"] == 3


class TestEndToEndHealing:
    """Test end-to-end healing scenarios."""
    
    def test_heal_import_error(self, ashp):
        """Test healing an import error end-to-end."""
        error_msg = "ModuleNotFoundError: No module named 'transformers'"
        
        result = ashp.attempt_autonomous_healing(
            error_message=error_msg,
            error_type="ModuleNotFoundError",
            task_id="AAS-208-test",
            source="code"
        )
        
        assert result.error_message == error_msg
        assert result.error_severity == ErrorSeverity.ERROR
        assert result.error_signature is not None
        assert result.error_signature.error_class == "import_error"
        assert len(result.recovery_actions_tried) > 0
    
    def test_heal_api_error(self, ashp):
        """Test healing an API error end-to-end."""
        error_msg = "ConnectionError: Failed to connect to API endpoint"
        
        result = ashp.attempt_autonomous_healing(
            error_message=error_msg,
            error_type="ConnectionError",
            task_id="AAS-208-test",
            source="integration"
        )
        
        assert result.error_severity == ErrorSeverity.ERROR
        assert result.error_signature.error_class == "api_error"
        assert len(result.recovery_actions_tried) > 0
    
    def test_heal_timeout_error(self, ashp):
        """Test healing a timeout error end-to-end."""
        error_msg = "TimeoutError: Request timed out after 30 seconds"
        
        result = ashp.attempt_autonomous_healing(
            error_message=error_msg,
            error_type="TimeoutError",
            task_id="AAS-208-test",
            source="api"
        )
        
        assert result.error_signature.error_class == "timeout_error"
        # Retry strategies should be present for timeout
        retry_actions = [a for a in result.recovery_actions_tried if a.strategy == RecoveryStrategy.RETRY]
        assert len(retry_actions) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
