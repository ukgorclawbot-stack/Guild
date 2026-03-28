# Handling Unexpected Answers: Best Practices Guide

**Date**: March 28, 2026  
**Audience**: Plugin developers, integration specialists  
**Scope**: AaroneousAutomationSuite 71 plugins  

---

## Executive Summary

When plugins receive "unexpected answers" — malformed responses, invalid types, missing fields, or protocol violations — the framework provides automated classification, retry logic, and graceful degradation.

This guide covers:
1. **Detection**: What is an "unexpected answer"?
2. **Classification**: How the framework categorizes it
3. **Response**: Automatic resilience patterns
4. **Prevention**: Design patterns to avoid them
5. **Testing**: Validating your error handling

---

## Part 1: What Is an "Unexpected Answer"?

### Examples of Unexpected Answers

#### 1. Type Mismatches
```python
# Expected: dict with {"status": "ok", "data": {...}}
# Got: "ok" (string instead of dict)
response = api_call()  # Returns "ok"
status = response["status"]  # TypeError!
```

**Framework Response**: 
- Category: UNEXPECTED_ANSWER
- Severity: HIGH
- Action: Log error, attempt retry, try fallback

#### 2. Missing Fields
```python
# Expected: {"user_id": 123, "name": "Alice"}
# Got: {"user_id": 123} (missing "name")
user = response  # KeyError when accessing user["name"]
```

**Framework Response**:
- Category: UNEXPECTED_ANSWER
- Severity: MEDIUM
- Action: Classify as validation error, can retry if transient

#### 3. Invalid Values
```python
# Expected: timestamp in ISO8601 format
# Got: "not-a-date"
timestamp = datetime.fromisoformat(response["timestamp"])  # ValueError!
```

**Framework Response**:
- Category: UNEXPECTED_ANSWER
- Severity: MEDIUM
- Action: Log remediation hint, attempt retry with backoff

#### 4. Protocol Violations
```python
# Expected: JSON response with {"error": null, "data": {...}}
# Got: "Internal Server Error" (HTML error page)
data = json.loads(response)  # JSONDecodeError!
```

**Framework Response**:
- Category: NETWORK or UNKNOWN
- Severity: HIGH
- Action: Identify as transient network issue, retry

#### 5. Attribute Errors
```python
# Expected: object with .user_id attribute
# Got: dict instead of object
user_id = response.user_id  # AttributeError!
```

**Framework Response**:
- Category: UNEXPECTED_ANSWER
- Severity: MEDIUM
- Action: Suggests schema validation

---

## Part 2: Automatic Classification in Detail

### The Classification Process

```
┌─ Plugin calls external service
│
├─ Exception occurs
│
├─ Framework captures: exception, function, plugin, attempt count
│
├─ ErrorClassifier.classify() analyzes:
│  ├─ Exception type (TypeError, ValueError, etc.)
│  ├─ Error message content
│  ├─ Context (retry attempts, has fallback)
│  └─ Plugin name (for future domain-specific rules)
│
├─ Produces ErrorClassification with:
│  ├─ category (UNEXPECTED_ANSWER, TIMEOUT, etc.)
│  ├─ severity (CRITICAL, HIGH, MEDIUM, LOW, INFO)
│  ├─ is_transient (can retry?)
│  ├─ can_retry (should retry?)
│  ├─ remediation_hint (actionable advice)
│  ├─ policy_gate_required (needs approval?)
│  └─ fallback_available (can degrade gracefully?)
│
└─ ResilienceEngine applies strategy (retry, fallback, fail-fast)
```

### Classification Rules for Unexpected Answers

| Exception Type | Category | Severity | Can Retry | Hint |
|---|---|---|---|---|
| TypeError | UNEXPECTED_ANSWER | HIGH | Varies | Check input/output schema |
| ValueError | UNEXPECTED_ANSWER | MEDIUM | Yes | Validate data format |
| KeyError | UNEXPECTED_ANSWER | MEDIUM | Yes | Missing required field |
| AttributeError | UNEXPECTED_ANSWER | MEDIUM | Yes | Object/dict mismatch |
| JSONDecodeError | NETWORK | HIGH | Yes | Response format changed |
| IndexError | UNEXPECTED_ANSWER | LOW | No | Array bounds issue |

---

## Part 3: Resilience Strategies

### Strategy 1: Automatic Retry with Exponential Backoff

**When to use**: Transient errors (network timeouts, rate limits)

```python
config = ResilienceConfig(
    max_retries=3,
    initial_backoff_seconds=1.0,
    backoff_multiplier=2.0,
)
# Attempt 1 fails → wait 1s → Attempt 2 fails → wait 2s → Attempt 3 fails → Error
```

### Strategy 2: Fallback to Degraded Mode

**When to use**: Non-critical functionality where partial results acceptable

```python
def get_user_full_profile(user_id):
    """Try to get full profile with recommendations"""
    # ... complex operation that might fail
    
def get_user_basic_profile(user_id):
    """Fallback: just get basic info, no recommendations"""
    return simple_user_query(user_id)

stable_get_profile = create_stable_plugin_wrapper(
    "user_service",
    get_user_full_profile,
    fallback_func=get_user_basic_profile,
)

# Caller doesn't need to know about fallback
result = stable_get_profile(user_id)
# Returns full profile OR basic profile (if full fails)
```

### Strategy 3: Circuit Breaker (Prevent Cascading Failures)

**When to use**: When dependent service is down or degraded

```python
# After 5 consecutive failures, stop trying for 5 minutes
# This prevents wasting resources on dead service
config = ResilienceConfig(
    circuit_breaker_threshold=5,
    circuit_breaker_timeout_seconds=300,
)

# First 5 attempts: try the service
# Attempt 6-300s: raise "Circuit breaker OPEN" immediately
# After 300s: try again
```

### Strategy 4: Validation + Normalization

**When to use**: Expected answers with slight format variations

```python
def validate_and_normalize_response(response):
    """Convert various response formats to canonical form"""
    
    # Handle both dict and object responses
    if isinstance(response, dict):
        data = response
    else:
        data = response.__dict__
    
    # Ensure required fields
    required = ["id", "status"]
    for field in required:
        if field not in data:
            raise ValueError(f"Missing required field: {field}")
    
    # Normalize values
    return {
        "id": str(data.get("id")),
        "status": data.get("status", "unknown").lower(),
        "metadata": data.get("metadata", {}),
    }

# Use as validator in wrapper
result = validate_and_normalize_response(raw_response)
```

---

## Part 4: Prevention Patterns

### Pattern 1: Strict Input Validation

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class UserResponse:
    id: int
    name: str
    email: str
    created_at: str
    
    @classmethod
    def from_dict(cls, data: dict) -> "UserResponse":
        """Create from dict with validation"""
        
        # Type checking
        if not isinstance(data, dict):
            raise TypeError(f"Expected dict, got {type(data)}")
        
        # Required fields
        required = ["id", "name", "email", "created_at"]
        missing = [f for f in required if f not in data]
        if missing:
            raise ValueError(f"Missing fields: {missing}")
        
        # Type validation
        if not isinstance(data["id"], int):
            raise TypeError(f"id must be int, got {type(data['id'])}")
        
        return cls(
            id=data["id"],
            name=str(data["name"]),  # Coerce to string
            email=str(data["email"]),
            created_at=data["created_at"],
        )

# Usage with framework
def get_user(user_id):
    raw_response = api_call(f"/users/{user_id}")
    return UserResponse.from_dict(raw_response)  # Will raise if invalid

wrapped = create_stable_plugin_wrapper("user_service", get_user)
user = wrapped(123)  # Framework will retry if validation fails
```

### Pattern 2: Defensive Defaulting

```python
def extract_nested_value(data, path, default=None):
    """Safely extract nested value with defaults"""
    
    parts = path.split(".")
    current = data
    
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        elif hasattr(current, part):
            current = getattr(current, part)
        else:
            return default
        
        if current is None:
            return default
    
    return current

# Usage
response = external_api_call()
user_name = extract_nested_value(response, "user.profile.name", default="Unknown")
# No KeyError or AttributeError, just "Unknown" if path doesn't exist
```

### Pattern 3: Response Schema Versioning

```python
class ResponseParser:
    """Handle multiple response schema versions"""
    
    CURRENT_VERSION = 2
    
    @staticmethod
    def parse(response, expected_version=None):
        """Parse and normalize response"""
        
        version = response.get("schema_version", 1)
        
        if version == 1:
            return ResponseParser._parse_v1(response)
        elif version == 2:
            return ResponseParser._parse_v2(response)
        else:
            raise ValueError(f"Unknown schema version: {version}")
    
    @staticmethod
    def _parse_v1(response):
        """Legacy schema: flat structure"""
        return {
            "id": response["id"],
            "status": response["status"],
            "data": response.get("content"),  # v1 used "content"
        }
    
    @staticmethod
    def _parse_v2(response):
        """Current schema: nested structure"""
        return {
            "id": response["id"],
            "status": response["status"],
            "data": response.get("data"),
        }

# Usage
result = ResponseParser.parse(external_response)
# Works with both schema versions!
```

### Pattern 4: Graceful Type Coercion

```python
class SafeTypeConverter:
    """Safely convert to expected types"""
    
    @staticmethod
    def to_int(value, default=0):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default
    
    @staticmethod
    def to_string(value, default=""):
        try:
            return str(value)
        except Exception:
            return default
    
    @staticmethod
    def to_datetime(value_str, default=None):
        try:
            return datetime.fromisoformat(value_str)
        except (TypeError, ValueError):
            return default or datetime.utcnow()
    
    @staticmethod
    def to_dict(value, default=None):
        if isinstance(value, dict):
            return value
        if hasattr(value, "__dict__"):
            return value.__dict__
        return default or {}

# Usage
user_id = SafeTypeConverter.to_int(response["id"], default=0)
created = SafeTypeConverter.to_datetime(response["created_at"])
# No exceptions, sensible defaults instead
```

---

## Part 5: Testing Error Handling

### Test 1: Verify Classification

```python
def test_unexpected_answer_classification():
    from core.stability_framework import DefaultErrorClassifier, ErrorCategory
    
    classifier = DefaultErrorClassifier()
    
    # Test TypeError classification
    error = TypeError("'str' object does not support item assignment")
    classification = classifier.classify(error, {
        "plugin_name": "api_client",
        "function_name": "parse_response",
    })
    
    assert classification.category == ErrorCategory.UNEXPECTED_ANSWER
    assert classification.severity.value in ["HIGH", "MEDIUM"]
    assert "schema" in classification.remediation_hint.lower()
```

### Test 2: Verify Retry Behavior

```python
def test_retry_on_unexpected_answer():
    from core.stability_framework import ResilienceEngine, ResilienceConfig
    
    call_count = 0
    
    def flaky_function():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ValueError("Server returned invalid JSON")
        return {"status": "ok"}
    
    engine = ResilienceEngine(config=ResilienceConfig(max_retries=5))
    result = engine.execute_with_resilience(
        flaky_function,
        context={"plugin_name": "test", "function_name": "flaky"}
    )
    
    assert call_count == 3  # Called 3 times before success
    assert result["status"] == "ok"
```

### Test 3: Verify Fallback

```python
def test_fallback_on_unexpected_answer():
    engine = ResilienceEngine(config=ResilienceConfig(max_retries=1))
    
    def unreliable():
        raise ValueError("Unexpected response format")
    
    def fallback():
        return {"status": "fallback", "data": []}
    
    result = engine.execute_with_resilience(
        unreliable,
        context={
            "plugin_name": "test",
            "function_name": "unreliable",
            "has_fallback": True,
        },
        fallback_func=fallback,
    )
    
    assert result["status"] == "fallback"
```

### Test 4: Verify Circuit Breaker

```python
def test_circuit_breaker_opens_on_repeated_failures():
    from core.stability_framework import CircuitBreaker
    
    breaker = CircuitBreaker(failure_threshold=3, timeout_seconds=60)
    
    def failing_func():
        raise ValueError("Test error")
    
    # First 3 attempts: execute (and fail)
    for i in range(3):
        with pytest.raises(ValueError):
            breaker.call(failing_func)
    
    # Circuit should now be open
    assert breaker.is_open
    
    # Fourth attempt: immediate failure
    with pytest.raises(RuntimeError, match="Circuit breaker is OPEN"):
        breaker.call(failing_func)
```

---

## Part 6: Monitoring & Observability

### Track Unexpected Answer Patterns

```python
from core.stability_framework import get_observability_collector

collector = get_observability_collector()

# Export metrics weekly
def export_weekly_metrics():
    metrics = collector.export_for_lane_d()
    
    unexpected_answers = [
        e for e in metrics["events"]
        if e["category"] == "unexpected_answer"
    ]
    
    plugins_with_issues = {}
    for event in unexpected_answers:
        plugin = event["plugin_name"]
        plugins_with_issues[plugin] = plugins_with_issues.get(plugin, 0) + 1
    
    return {
        "total_unexpected_answers": len(unexpected_answers),
        "by_plugin": plugins_with_issues,
        "trends": compute_trends(metrics),
    }
```

### Alert on Patterns

```python
def check_for_alert_conditions(metrics):
    """Check if metrics warrant alerts"""
    
    alerts = []
    
    # Alert: same plugin 20+ times in an hour
    plugin_counts = metrics["by_plugin"]
    for plugin, count in plugin_counts.items():
        if count >= 20:
            alerts.append({
                "severity": "HIGH",
                "message": f"Plugin {plugin} had {count} errors in 1 hour",
                "recommendation": f"Review {plugin} error logs and configuration",
            })
    
    # Alert: new error category spike
    # (Compare against moving average)
    
    return alerts
```

---

## Best Practices Summary

### DO ✅
- ✅ Validate inputs before processing
- ✅ Use TypedDict or dataclasses for expected shapes
- ✅ Provide sensible defaults for optional fields
- ✅ Log context when errors occur (plugin, function, data)
- ✅ Test error paths explicitly
- ✅ Implement fallbacks for graceful degradation
- ✅ Monitor classification and retry patterns
- ✅ Version your response schemas

### DON'T ❌
- ❌ Assume external responses are always valid
- ❌ Use bare `except:` (catches too much)
- ❌ Ignore "unexpected answer" errors silently
- ❌ Return None for all errors (use explicit error types)
- ❌ Hardcode retry counts (use ResilienceConfig)
- ❌ Skip integration tests for error cases
- ❌ Assume your response format will never change
- ❌ Log sensitive data in error messages

---

## References

- `core/stability_framework.py` - Core implementation
- `docs/STABILITY_FRAMEWORK_INTEGRATION_GUIDE.md` - Integration guide
- `docs/planning/LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md` - Reliability roadmap
- `tests/test_stability_framework.py` - Test examples

---

**Created**: March 28, 2026  
**Author**: OpenCode Stability Framework  
**License**: Same as AaroneousAutomationSuite
