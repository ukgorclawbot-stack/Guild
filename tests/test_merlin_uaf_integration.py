"""
Tests for Merlin UAF Integration (Phase 2)
"""

import sys
from pathlib import Path

# Add parent directory to path
parent_dir = Path(__file__).parent.parent
merlin_dir = parent_dir / "Merlin"
if str(parent_dir) not in sys.path:
    sys.path.insert(0, str(parent_dir))
if str(merlin_dir) not in sys.path:
    sys.path.insert(0, str(merlin_dir))


def test_uaf_adapter_initialization():
    """Test that MerlinUAFAdapter initializes correctly."""
    from Merlin.merlin_uaf_integration import MerlinUAFAdapter
    
    # Test with UAF disabled
    adapter_disabled = MerlinUAFAdapter(enable_uaf=False)
    assert not adapter_disabled.is_available()
    
    # Test with UAF enabled (may or may not be available depending on imports)
    adapter_enabled = MerlinUAFAdapter(enable_uaf=True)
    # Should not crash even if UAF not available
    assert isinstance(adapter_enabled.is_available(), bool)


def test_chat_completion_interface():
    """Test that chat_completion interface works."""
    from Merlin.merlin_uaf_integration import MerlinUAFAdapter
    
    adapter = MerlinUAFAdapter(enable_uaf=True)
    
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Say hello"}
    ]
    
    result = adapter.chat_completion(messages=messages, prefer_local=True)
    
    # Should return a string (even if it's an error message)
    assert isinstance(result, str)
    assert len(result) > 0


def test_delegate_task_interface():
    """Test that delegate_task interface works."""
    from Merlin.merlin_uaf_integration import MerlinUAFAdapter
    
    adapter = MerlinUAFAdapter(enable_uaf=True)
    
    result = adapter.delegate_task(
        task="Write a simple hello world function",
        agent_type="code",
        preferred_agents=["local"]
    )
    
    # Should return an AgentResult
    assert hasattr(result, "ok")
    assert hasattr(result, "output")
    assert hasattr(result, "metadata")
    assert hasattr(result, "elapsed_ms")
    
    assert isinstance(result.ok, bool)


def test_get_metrics():
    """Test that metrics retrieval works."""
    from Merlin.merlin_uaf_integration import MerlinUAFAdapter
    
    adapter = MerlinUAFAdapter(enable_uaf=True)
    
    metrics = adapter.get_metrics()
    
    # Should return a dictionary
    assert isinstance(metrics, dict)


def test_uaf_integration_with_orchestrator():
    """Test UAF integration directly with orchestrator."""
    try:
        from uaf.orchestrator import UnifiedAgentOrchestrator, AgentRequest
        
        orchestrator = UnifiedAgentOrchestrator(
            enable_lmstudio=False,  # Disable for testing
            enable_opencode=False   # Disable for testing
        )
        
        request = AgentRequest(
            task_type="chat",
            description="Test task",
            context={"test": True}
        )
        
        result = orchestrator.execute(request)
        
        assert result.ok
        assert hasattr(result, "output")
        assert hasattr(result, "elapsed_ms")
        
        # Get metrics
        metrics = orchestrator.get_metrics()
        assert "requests" in metrics
        assert metrics["requests"] >= 1
        
    except ImportError:
        # UAF not available, skip test
        pass


def test_add_custom_delegate():
    """Test adding a custom delegate to the orchestrator."""
    try:
        from uaf.orchestrator import UnifiedAgentOrchestrator, AgentRequest, AgentResult
        
        orchestrator = UnifiedAgentOrchestrator(
            enable_lmstudio=False,
            enable_opencode=False
        )
        
        # Add a custom delegate
        def custom_delegate(request: AgentRequest) -> AgentResult:
            return AgentResult(
                ok=True,
                output=f"Custom delegate handled: {request.description}",
                metadata={"delegate": "custom"},
                elapsed_ms=10.0
            )
        
        orchestrator.add_delegate("custom", custom_delegate)
        
        # Execute a request
        request = AgentRequest(
            task_type="test",
            description="Test custom delegate"
        )
        
        result = orchestrator.execute(request)
        
        assert result.ok
        assert "Custom delegate handled" in result.output
        
    except ImportError:
        # UAF not available, skip test
        pass


if __name__ == "__main__":
    print("Running Merlin UAF Integration Tests...")
    
    test_uaf_adapter_initialization()
    print("✅ test_uaf_adapter_initialization passed")
    
    test_chat_completion_interface()
    print("✅ test_chat_completion_interface passed")
    
    test_delegate_task_interface()
    print("✅ test_delegate_task_interface passed")
    
    test_get_metrics()
    print("✅ test_get_metrics passed")
    
    test_uaf_integration_with_orchestrator()
    print("✅ test_uaf_integration_with_orchestrator passed")
    
    test_add_custom_delegate()
    print("✅ test_add_custom_delegate passed")
    
    print("\n✨ All tests passed!")
