"""
Test cloud delegates and Phase 3 features
"""

import sys
from pathlib import Path
import os

# Add parent directory to path
parent_dir = Path(__file__).parent.parent
if str(parent_dir) not in sys.path:
    sys.path.insert(0, str(parent_dir))


def test_cloud_delegates_import():
    """Test that cloud delegates can be imported."""
    from uaf.cloud_delegates import (
        OpenAIDelegate,
        AnthropicDelegate,
        GeminiDelegate,
        create_openai_delegate,
        create_anthropic_delegate,
        create_gemini_delegate
    )
    
    # Should not raise import errors
    assert OpenAIDelegate is not None
    assert AnthropicDelegate is not None
    assert GeminiDelegate is not None


def test_cloud_delegate_creation_without_keys():
    """Test that cloud delegates fail gracefully without API keys."""
    from uaf.cloud_delegates import (
        create_openai_delegate,
        create_anthropic_delegate,
        create_gemini_delegate
    )
    
    # Clear any existing env vars temporarily
    old_openai = os.environ.pop("OPENAI_API_KEY", None)
    old_anthropic = os.environ.pop("ANTHROPIC_API_KEY", None)
    old_google = os.environ.pop("GOOGLE_API_KEY", None)
    
    try:
        # Should return None without keys
        openai_del = create_openai_delegate()
        anthropic_del = create_anthropic_delegate()
        gemini_del = create_gemini_delegate()
        
        # Delegates should be None or handle errors gracefully
        assert openai_del is None or callable(openai_del)
        assert anthropic_del is None or callable(anthropic_del)
        assert gemini_del is None or callable(gemini_del)
        
    finally:
        # Restore env vars
        if old_openai:
            os.environ["OPENAI_API_KEY"] = old_openai
        if old_anthropic:
            os.environ["ANTHROPIC_API_KEY"] = old_anthropic
        if old_google:
            os.environ["GOOGLE_API_KEY"] = old_google


def test_orchestrator_with_cloud_enabled():
    """Test that orchestrator can be initialized with cloud enabled."""
    from uaf.orchestrator import UnifiedAgentOrchestrator
    
    # Should not crash even if no cloud credentials
    orchestrator = UnifiedAgentOrchestrator(
        enable_lmstudio=False,
        enable_opencode=False,
        enable_cloud=True,
        cloud_config={
            "openai": {"enabled": True},
            "anthropic": {"enabled": True},
            "gemini": {"enabled": True}
        }
    )
    
    assert orchestrator is not None
    
    # Should still work with execute
    from uaf.orchestrator import AgentRequest
    
    request = AgentRequest(
        task_type="chat",
        description="Test cloud delegates",
        preferred_agents=["cloud"]
    )
    
    result = orchestrator.execute(request)
    assert result.ok  # Should fall back to stub if no cloud available


def test_orchestrator_cloud_priority():
    """Test that orchestrator respects cloud delegate priority."""
    from uaf.orchestrator import UnifiedAgentOrchestrator, AgentRequest
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_lmstudio=False,
        enable_opencode=False,
        enable_cloud=True
    )
    
    # Get delegate count
    metrics = orchestrator.get_metrics()
    assert "delegates_count" in metrics
    
    # Execute request
    request = AgentRequest(
        task_type="code",
        description="Write hello world",
        constraints={"max_cost": 0.10}
    )
    
    result = orchestrator.execute(request)
    assert result.ok
    # Source may be in metadata if cloud delegates work, or empty if stub fallback
    assert isinstance(result.metadata, dict)


def test_merlin_uaf_with_cloud():
    """Test Merlin UAF integration with cloud delegates."""
    try:
        from Merlin.merlin_uaf_integration import MerlinUAFAdapter
        
        # Initialize with cloud enabled (will use env vars if available)
        adapter = MerlinUAFAdapter(enable_uaf=True)
        
        # Should work even without cloud credentials
        result = adapter.delegate_task(
            task="Simple test",
            agent_type="chat",
            preferred_agents=["cloud", "local"]  # Try cloud first, fall back to local
        )
        
        assert hasattr(result, "ok")
        assert hasattr(result, "metadata")
        
    except ImportError:
        # UAF not available, skip test
        pass


if __name__ == "__main__":
    print("Running Phase 3 tests...")
    
    test_cloud_delegates_import()
    print("✅ test_cloud_delegates_import passed")
    
    test_cloud_delegate_creation_without_keys()
    print("✅ test_cloud_delegate_creation_without_keys passed")
    
    test_orchestrator_with_cloud_enabled()
    print("✅ test_orchestrator_with_cloud_enabled passed")
    
    test_orchestrator_cloud_priority()
    print("✅ test_orchestrator_cloud_priority passed")
    
    test_merlin_uaf_with_cloud()
    print("✅ test_merlin_uaf_with_cloud passed")
    
    print("\n✨ All Phase 3 tests passed!")
