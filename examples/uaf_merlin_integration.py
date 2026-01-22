"""Example: Integrating Merlin with the Unified Agent Framework.

This demonstrates how Merlin can use the UAF to delegate tasks to
specialized agents (local models, cloud APIs, OpenCode adapter, etc.)
with smart routing, cost optimization, and graceful fallback.
"""

from uaf.merlin_core import MerlinUAFBridge
from uaf.orchestrator import UnifiedAgentOrchestrator, AgentRequest


def merlin_chat_example():
    """Simulate Merlin receiving a chat message and delegating work."""
    
    # Initialize the orchestrator with auto-discovery of local agents
    orchestrator = UnifiedAgentOrchestrator(
        enable_lmstudio=True,   # Auto-discovers LM Studio
        enable_opencode=True,   # Auto-discovers OpenCode adapter
    )
    
    # Create Merlin's bridge to UAF
    merlin = MerlinUAFBridge(orchestrator=orchestrator)
    
    # User asks Merlin to write code
    user_query = "Write a Python function to calculate Fibonacci numbers"
    
    print(f"User: {user_query}\n")
    print("Merlin: Analyzing your request...\n")
    
    # Merlin delegates to UAF with specific constraints
    result = merlin.delegate(
        task=user_query,
        agent_type="code",           # Hint: this is a code generation task
        thoroughness="medium",       # Quality level
        preferred_agents=["local"],  # Try local models first (cost optimization)
        constraints={
            "max_cost": 0.05,        # Budget limit
            "language": "Python"
        }
    )
    
    if result.ok:
        print(f"Merlin: Done! Here's what I generated:\n")
        print(f"Output: {result.output}")
        print(f"Time: {result.elapsed_ms:.2f}ms")
    else:
        print(f"Merlin: Sorry, I encountered an error: {result.output}")


def merlin_complex_task_example():
    """Merlin breaks down a complex task into multiple agent calls."""
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_lmstudio=True,
        enable_opencode=True,
    )
    merlin = MerlinUAFBridge(orchestrator=orchestrator)
    
    # Complex request requiring multiple steps
    user_query = "Build a REST API for user authentication"
    
    print(f"User: {user_query}\n")
    print("Merlin: I'll break this into steps...\n")
    
    # Step 1: Research best practices
    print("Step 1: Researching authentication best practices...")
    research_result = merlin.delegate(
        task="Research authentication best practices for REST APIs",
        agent_type="research",
        thoroughness="high",
        preferred_agents=["local", "openai"],  # Try local first, fall back to OpenAI
    )
    
    # Step 2: Generate code
    print("\nStep 2: Generating authentication middleware...")
    code_result = merlin.delegate(
        task="Generate JWT authentication middleware for Python FastAPI",
        agent_type="code",
        context={"research": research_result.output},  # Pass research context
        preferred_agents=["local", "copilot"],
    )
    
    # Step 3: Security review
    print("\nStep 3: Running security audit...")
    review_result = merlin.delegate(
        task="Review authentication code for security vulnerabilities",
        agent_type="review",
        context={"code": code_result.output},
        preferred_agents=["openai"],  # Use cloud for critical security review
    )
    
    print("\n✅ Merlin: All steps complete!")
    print(f"Total time: {research_result.elapsed_ms + code_result.elapsed_ms + review_result.elapsed_ms:.2f}ms")


def merlin_cost_aware_example():
    """Demonstrate cost-aware routing with budget constraints."""
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_lmstudio=True,
        enable_opencode=True,
    )
    merlin = MerlinUAFBridge(orchestrator=orchestrator)
    
    # Simple task - use free local model
    print("Simple task (cost-optimized):")
    result1 = merlin.delegate(
        task="Explain what a REST API is",
        agent_type="chat",
        preferred_agents=["local"],  # Free!
        constraints={"max_cost": 0.0}
    )
    print(f"✅ Used: local model (cost: $0.00)\n")
    
    # Complex reasoning - worth paying for quality
    print("Complex reasoning task (quality-optimized):")
    result2 = merlin.delegate(
        task="Design a distributed system architecture for 1M concurrent users",
        agent_type="architect",
        preferred_agents=["openai", "anthropic"],  # High-quality models
        constraints={"max_cost": 0.50},
        thoroughness="very_thorough"
    )
    print(f"✅ Used: cloud model (estimated cost: $0.05)\n")


def direct_orchestrator_example():
    """Advanced users can bypass Merlin and use UAO directly."""
    
    orchestrator = UnifiedAgentOrchestrator()
    
    # Create request manually with full control
    request = AgentRequest(
        task_type="code_generation",
        description="Generate unit tests for a FastAPI endpoint",
        context={
            "endpoint": "/api/users",
            "framework": "pytest"
        },
        constraints={
            "max_cost": 0.10,
            "max_latency_ms": 5000,
        },
        preferred_agents=["local", "copilot", "openai"],
        thoroughness="high",
        agent_hint="code"
    )
    
    result = orchestrator.execute(request)
    
    print(f"Direct UAO execution:")
    print(f"Success: {result.ok}")
    print(f"Output: {result.output}")
    print(f"Metrics: {orchestrator.metrics}")


if __name__ == "__main__":
    print("=== Merlin UAF Integration Examples ===\n")
    
    print("Example 1: Simple chat delegation")
    print("-" * 50)
    merlin_chat_example()
    
    print("\n\nExample 2: Complex multi-step task")
    print("-" * 50)
    merlin_complex_task_example()
    
    print("\n\nExample 3: Cost-aware routing")
    print("-" * 50)
    merlin_cost_aware_example()
    
    print("\n\nExample 4: Direct orchestrator usage")
    print("-" * 50)
    direct_orchestrator_example()
