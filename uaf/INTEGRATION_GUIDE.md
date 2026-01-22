# UAF Phase 1 Integration Guide

## Quick Start

### For Merlin Developers

Add UAF delegation to Merlin:

```python
from uaf.merlin_core import MerlinUAFBridge

# In your Merlin initialization
bridge = MerlinUAFBridge()

# When user asks Merlin to do something
result = bridge.delegate(
    task="User's request here",
    agent_type="code",  # or "chat", "research", "review", etc.
    thoroughness="medium",
    preferred_agents=["local"],  # Try free models first
    constraints={"max_cost": 0.10}
)

if result.ok:
    # Send result back to user
    send_to_user(result.output)
```

### For Direct UAO Usage

```python
from uaf.orchestrator import UnifiedAgentOrchestrator, AgentRequest

orchestrator = UnifiedAgentOrchestrator()

request = AgentRequest(
    task_type="code_generation",
    description="Build a REST endpoint",
    context={"framework": "FastAPI"},
    constraints={"max_cost": 0.05}
)

result = orchestrator.execute(request)
```

## Current Capabilities (Phase 1)

✅ **Auto-discovery**
- LM Studio local models (if installed)
- OpenCode adapter fallback stack
- Graceful degradation when unavailable

✅ **Smart Routing**
- Tries delegates in priority order
- Falls back to stub if all fail
- Non-breaking for existing code

✅ **Metrics**
- Request count
- Success/failure tracking
- Latency measurements

## Configuration

### Enable/Disable Delegates

```python
orchestrator = UnifiedAgentOrchestrator(
    enable_lmstudio=True,   # Auto-discover LM Studio
    enable_opencode=True,   # Auto-discover OpenCode adapter
)
```

### Custom Delegates

```python
def my_delegate(request: AgentRequest) -> AgentResult:
    # Your custom agent logic
    return AgentResult(ok=True, output={"result": "done"})

orchestrator = UnifiedAgentOrchestrator(
    delegates=[my_delegate],
    enable_lmstudio=False,
    enable_opencode=False
)
```

## Agent Type Hints

Common agent types:
- `"code"` - Code generation
- `"chat"` - Conversational responses
- `"research"` - Information gathering
- `"review"` - Code/security review
- `"debug"` - Bug fixing
- `"architect"` - System design

## Thoroughness Levels

- `"quick"` - Fast, lower quality
- `"medium"` - Balanced (default)
- `"high"` - Thorough
- `"very_thorough"` - Maximum quality

## Constraints

```python
constraints = {
    "max_cost": 0.50,           # Budget limit in USD
    "max_latency_ms": 5000,     # Time limit
    "language": "Python",       # Target language
    "framework": "FastAPI"      # Specific framework
}
```

## Examples

See `examples/uaf_merlin_integration.py` for complete usage patterns.

## Testing

```bash
pytest tests/test_uaf_orchestrator.py tests/test_uaf_merlin_bridge.py -v
```

## What's Next (Phase 2+)

🚧 **Coming Soon:**
- Cloud API integrations (OpenAI, Gemini, Anthropic)
- Advanced routing strategies
- Cost tracking and budgets
- Performance analytics
- Web UI dashboard
- Parallel execution
- Caching layer

## Troubleshooting

**Q: UAO returns stub responses**  
A: No delegates are available. Check:
- LM Studio is running on `localhost:1234`
- OpenCode adapter exists at `tools/opencode_adapter/`

**Q: Tests fail with import errors**  
A: Ensure you're in the AAS root directory and have dependencies installed.

**Q: How do I add a new delegate?**  
A: See the custom delegate example above, or extend `UnifiedAgentOrchestrator._maybe_load_*_delegate()` methods.
