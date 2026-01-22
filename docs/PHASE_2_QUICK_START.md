# Phase 2 Quick Start Guide

## Getting Started with Merlin UAF Integration

### For Python Developers

#### Basic Usage

```python
from Merlin.merlin_uaf_integration import get_uaf_adapter

# Get the global adapter instance
adapter = get_uaf_adapter()

# Check if UAF is available
if adapter.is_available():
    print("✅ UAF is ready!")
else:
    print("❌ UAF not available - using fallback")
```

#### Chat Completion

```python
# Simple chat
result = adapter.chat_completion(
    messages=[
        {"role": "user", "content": "Explain decorators in Python"}
    ],
    prefer_local=True  # Use local models first (free!)
)
print(result)
```

#### Task Delegation with Constraints

```python
# Code generation with cost limit
result = adapter.delegate_task(
    task="Write a REST API client for GitHub",
    agent_type="code",
    preferred_agents=["local"],
    constraints={
        "max_cost": 0.05,      # Max $0.05
        "max_tokens": 2000,    # Limit output length
        "temperature": 0.7
    }
)

if result.ok:
    print(result.output)
    print(f"Took {result.elapsed_ms:.2f}ms")
else:
    print(f"Failed: {result.metadata.get('error')}")
```

#### Get Metrics

```python
metrics = adapter.get_metrics()
print(f"Total requests: {metrics['requests']}")
print(f"Failures: {metrics['failures']}")
print(f"Success rate: {metrics['success_rate_percent']}%")
print(f"Avg latency: {metrics['average_latency_ms']}ms")
```

### For REST API Users

#### Check UAF Status

```bash
curl http://localhost:8000/merlin/uaf/status
```

**Response:**
```json
{
  "available": true,
  "metrics": {
    "requests": 42,
    "failures": 2,
    "success_count": 40,
    "success_rate_percent": 95.24
  }
}
```

#### Execute a Task

```bash
curl -X POST http://localhost:8000/merlin/uaf/task \
  -H "Content-Type: application/json" \
  -d '{
    "task": "Write a Python function to validate email addresses",
    "agent_type": "code",
    "thoroughness": "normal",
    "preferred_agents": ["local"]
  }'
```

#### Chat Completion

```bash
curl -X POST http://localhost:8000/merlin/uaf/chat \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "system", "content": "You are a helpful assistant."},
      {"role": "user", "content": "What is the capital of France?"}
    ],
    "prefer_local": true
  }'
```

#### Decompose Complex Task

```bash
curl -X POST http://localhost:8000/merlin/uaf/decompose \
  -H "Content-Type: application/json" \
  -d '{
    "task": "Build a secure user authentication system",
    "max_subtasks": 8,
    "detail_level": "thorough"
  }'
```

**Response:**
```json
{
  "ok": true,
  "subtasks": [
    {
      "id": "task1",
      "description": "Design database schema for users",
      "agent_type": "architect",
      "estimated_duration_s": 120,
      "dependencies": []
    },
    {
      "id": "task2",
      "description": "Implement password hashing",
      "agent_type": "code",
      "estimated_duration_s": 180,
      "dependencies": ["task1"]
    }
  ],
  "execution_plan": "Execute sequentially respecting dependencies"
}
```

### Agent Types

Use these values for `agent_type`:

- **`"chat"`** - Conversational responses, Q&A
- **`"code"`** - Code generation, refactoring
- **`"research"`** - Information gathering, analysis
- **`"review"`** - Code review, security auditing
- **`"debug"`** - Bug fixing, troubleshooting
- **`"architect"`** - System design, planning
- **`"summarization"`** - Summarizing documents
- **`"translation"`** - Language translation

### Thoroughness Levels

- **`"quick"`** - Fast, less detailed responses
- **`"normal"`** - Balanced speed and quality (default)
- **`"thorough"`** - Slower, more detailed responses

### Preferred Agents

- **`["local"]`** - Use local models (LM Studio, Ollama) - FREE
- **`["cloud"]`** - Use cloud APIs (OpenAI, Gemini, etc.)
- **`["local", "cloud"]`** - Try local first, fall back to cloud
- **`null`** - Let UAF decide automatically

### Common Constraints

```python
constraints = {
    "max_cost": 0.10,           # Max cost in USD
    "max_tokens": 4000,         # Max output tokens
    "max_time": 300,            # Max time in seconds
    "temperature": 0.7,         # Creativity (0.0 - 1.0)
    "preferred_model": "gpt-4", # Specific model name
    "response_format": "json"   # Output format
}
```

## Integration Patterns

### Pattern 1: Replace Existing LLM Backend

**Before:**
```python
from merlin_parallel_llm import parallel_llm_backend

response = parallel_llm_backend.chat_completion(
    messages=messages,
    model="gpt-4"
)
```

**After:**
```python
from Merlin.merlin_uaf_integration import get_uaf_adapter

adapter = get_uaf_adapter()
response = adapter.chat_completion(
    messages=messages,
    prefer_local=True  # Try local models first!
)
```

**Benefits:**
- Automatic cost optimization
- Intelligent fallback
- Better metrics tracking

### Pattern 2: Add Custom Delegate

```python
from uaf.orchestrator import AgentRequest, AgentResult

def my_custom_agent(request: AgentRequest) -> AgentResult:
    # Your custom logic here
    if "special_keyword" in request.description:
        return AgentResult(
            ok=True,
            output="Custom response!",
            metadata={"source": "custom_agent"}
        )
    # Let other delegates handle it
    return AgentResult(ok=False, output="Not handled")

adapter = get_uaf_adapter()
adapter.add_custom_delegate("my_agent", my_custom_agent)
```

### Pattern 3: Task Progress Tracking

```python
import time

# Start complex task
task = "Build a complete web application"
result = adapter.delegate_task(
    task=task,
    agent_type="architect",
    thoroughness="thorough"
)

# Get initial metrics
metrics_before = adapter.get_metrics()

# ... do more work ...

# Check progress
metrics_after = adapter.get_metrics()
new_requests = metrics_after["requests"] - metrics_before["requests"]
print(f"Processed {new_requests} additional requests")
```

## Troubleshooting

### UAF Not Available

**Problem:** `adapter.is_available()` returns `False`

**Solutions:**
1. Check that `uaf/` package exists in parent directory
2. Verify imports: `from uaf.orchestrator import UnifiedAgentOrchestrator`
3. Check Python path includes AaroneousAutomationSuite root
4. Review server logs for import errors

### LM Studio Not Detected

**Problem:** Local models not being used

**Solutions:**
1. Ensure LM Studio is running on `localhost:1234`
2. Check that `lm-studio-parallel-agents/` directory exists
3. Verify `opencode_lmstudio_bridge.py` module is present
4. Test LM Studio directly: `curl http://localhost:1234/v1/models`

### High Latency

**Problem:** Tasks taking too long

**Solutions:**
1. Use `thoroughness="quick"` for faster responses
2. Set `constraints={"max_tokens": 1000}` to limit output
3. Prefer local models: `preferred_agents=["local"]`
4. Check metrics: `adapter.get_metrics()` to identify bottlenecks

### Stub Responses

**Problem:** Getting "UAO stub execution" messages

**Cause:** No delegates are available (LM Studio and OpenCode not found)

**Solutions:**
1. Start LM Studio with a model loaded
2. Ensure `tools/opencode_adapter/` exists
3. Consider adding cloud API delegates (Phase 3)

## Examples Directory

See full working examples:
- `examples/uaf_merlin_integration.py` - Comprehensive examples
- `tests/test_merlin_uaf_integration.py` - Test patterns

## Performance Tips

1. **Use Local First**: Set `prefer_local=True` for free inference
2. **Cache Results**: Store responses for repeated queries
3. **Batch Requests**: Group similar tasks together
4. **Set Constraints**: Always specify `max_cost` and `max_tokens`
5. **Monitor Metrics**: Use `get_metrics()` to identify optimization opportunities

## API Authentication

If Merlin API requires authentication:

```python
import requests

headers = {
    "X-Merlin-Key": "your-api-key-here"
}

response = requests.post(
    "http://localhost:8000/merlin/uaf/task",
    json={"task": "...", "agent_type": "code"},
    headers=headers
)
```

## Next Steps

- **Phase 3**: Web UI for visual management
- **Cloud APIs**: Add OpenAI, Gemini, Anthropic delegates
- **Caching**: Implement intelligent response caching
- **Streaming**: Add streaming response support

## Support

For issues or questions:
1. Check logs: `Merlin/merlin.log`
2. Run tests: `pytest tests/test_merlin_uaf_integration.py -v`
3. Review metrics: `GET /merlin/uaf/metrics`
4. Consult documentation: `docs/UNIFIED_AGENT_FRAMEWORK.md`
