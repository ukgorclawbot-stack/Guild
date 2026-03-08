# Federation Capability Adapter

## Overview
The Federation Capability Adapter plugin exposes the top-5 mined capabilities as federation-wide services accessible across all AAS repos (Guild, Library, Merlin, Maelstrom, MyFortress, Workbench, AndroidApp).

**Miner Source**: Generated from `capability_miner` v0.1.0 on 2026-03-06  
**Federation Authority**: Library  
**Plugin Version**: 0.1.0

---

## Capabilities Exposed

### 1. `federation.capability.build_validation`
**Source**: Workbench `https_release_enforcer` plugin  
**Score**: 8.0 (highest priority)  
**Contract**: [build_validation.schema.json](../Library/contracts/capabilities/build_validation.schema.json)

**Operations**:
- `validate`: Validate build configuration against security policies
- `get_policy`: Get security policy for specific URL

**Request Example**:
```json
{
  "capability_id": "federation.capability.build_validation",
  "version": "0.1.0",
  "request": {
    "operation": "validate",
    "config": {
      "target_env": "production",
      "urls": ["https://api.example.com"],
      "enforce_https": true
    }
  }
}
```

**Response Example**:
```json
{
  "ok": true,
  "valid": false,
  "violations": [
    {
      "severity": "error",
      "message": "HTTP URL found in production config",
      "url": "http://insecure.example.com"
    }
  ]
}
```

---

### 2. `federation.capability.log_export`
**Source**: Workbench `log_export_manager` plugin  
**Score**: 7.25  
**Contract**: [log_management.schema.json](../Library/contracts/capabilities/log_management.schema.json)

**Operations**:
- `export`: Export logs with filtering and format options

**Request Example**:
```json
{
  "capability_id": "federation.capability.log_export",
  "version": "0.1.0",
  "request": {
    "operation": "export",
    "log_filter": {
      "start_time": "2026-03-06T00:00:00Z",
      "level": ["ERROR", "CRITICAL"]
    },
    "export_format": "json"
  }
}
```

**Response Example**:
```json
{
  "ok": true,
  "export_path": "artifacts/logs/export_20260306_120000.json",
  "export_id": "exp-abc123",
  "log_count": 42
}
```

---

### 3. `federation.capability.log_share`
**Source**: Workbench `log_export_manager` plugin  
**Score**: 7.5  
**Contract**: [log_management.schema.json](../Library/contracts/capabilities/log_management.schema.json)

**Operations**:
- `share`: Share exported logs to destinations

**Request Example**:
```json
{
  "capability_id": "federation.capability.log_share",
  "version": "0.1.0",
  "request": {
    "operation": "share",
    "export_result": {
      "export_path": "artifacts/logs/export_20260306_120000.json",
      "export_id": "exp-abc123"
    },
    "share_options": {
      "destination": "remote",
      "remote_url": "https://telemetry.aaroneous.dev/ingest"
    }
  }
}
```

**Response Example**:
```json
{
  "ok": true,
  "share_result": {
    "shared": true,
    "destination": "remote",
    "share_url": "https://telemetry.aaroneous.dev/logs/exp-abc123"
  }
}
```

---

### 4. `federation.capability.operation_state`
**Source**: Merlin `tests/conftest.py`  
**Score**: 7.05  
**Contract**: [operation_state.schema.json](../Library/contracts/capabilities/operation_state.schema.json)

**Operations**:
- `reset`: Reset operation request state
- `get`: Get current operation state
- `set`: Set operation state

**Request Example (reset)**:
```json
{
  "capability_id": "federation.capability.operation_state",
  "version": "0.1.0",
  "request": {
    "operation": "reset"
  }
}
```

**Response Example**:
```json
{
  "ok": true,
  "reset_count": 1
}
```

---

## Usage

### CLI (via hub.py)
```bash
# Health check
python hub.py plugin --name federation_capability_adapter --action health

# Build validation
python hub.py plugin --name federation_capability_adapter --action build_validation \
  --args '{"operation": "validate", "config": {...}}'

# Log export
python hub.py plugin --name federation_capability_adapter --action log_export \
  --args '{"log_filter": {...}, "export_format": "json"}'
```

### Programmatic (Python)
```python
from plugins.federation_capability_adapter.plugin import FederationCapabilityAdapter

adapter = FederationCapabilityAdapter()

# Build validation
result = adapter.build_validation({
    "operation": "validate",
    "config": {
        "target_env": "production",
        "urls": ["https://api.example.com"],
        "enforce_https": True
    }
})

# Log export
result = adapter.log_export({
    "log_filter": {
        "level": ["ERROR", "CRITICAL"]
    },
    "export_format": "json"
})
```

---

## Architecture

### Dynamic Loading
The adapter uses `importlib.util` to dynamically load source plugins/modules at runtime:
- **Workbench plugins**: `plugins/https_release_enforcer.py`, `plugins/log_export_manager.py`
- **Merlin modules**: `tests/conftest.py`

This avoids tight coupling and allows federation capabilities to work even if source repos are unavailable (graceful degradation).

### Federation Contracts
All capabilities follow JSON Schema contracts in `Library/contracts/capabilities/`:
- `build_validation.schema.json`
- `log_management.schema.json`
- `operation_state.schema.json`

Contracts define request/response structure, validation rules, and capability metadata.

### Error Handling
- Returns `{"ok": false, "error": "..."}` if source plugin/module unavailable
- Validates required request fields before delegation
- Catches exceptions from source functions and returns structured errors

---

## Dependencies

### Required
- Python 3.10+ (for `importlib.util`)
- AAS hub environment

### Optional (for full functionality)
- **Workbench**: `plugins/https_release_enforcer.py`, `plugins/log_export_manager.py`
- **Merlin**: `tests/conftest.py` with `reset_operation_request_state` fixture

Capabilities gracefully degrade if dependencies unavailable.

---

## Integration

### Hub Registration
Plugin registered in hub via `aas-plugin.json`:
```json
{
  "id": "federation_capability_adapter",
  "capabilities": [
    "federation.capability.build_validation",
    "federation.capability.log_export",
    "federation.capability.log_share",
    "federation.capability.operation_state"
  ]
}
```

### Library Registry
Capabilities registered in `Library/contracts/registry.json` (update pending).

### Cross-Repo Access
Any repo in the federation can invoke these capabilities via:
1. Hub CLI: `python hub.py plugin --name federation_capability_adapter --action <capability>`
2. REST API (if hub exposes HTTP endpoints)
3. Direct Python import (if plugin installed)

---

## Roadmap

### Immediate (v0.1.0)
- ✅ Implement top-5 mined capabilities
- ✅ Define JSON Schema contracts
- ✅ Dynamic loading from source repos
- ⏳ Update Library registry
- ⏳ Integration tests

### Future (v0.2.0+)
- Add remaining mined capabilities (15+ candidates)
- Implement capability versioning strategy
- Add federation telemetry/observability
- Support async/concurrent invocations
- Add capability discovery service
- Implement federation service mesh routing

---

## Metadata

**Source**: [capability_miner](../plugins/capability_miner/) plugin  
**Miner Version**: 0.1.0  
**Mined Date**: 2026-03-06  
**Top 5 Selection Criteria**: Federation utility pattern scoring (validate, share, export, policy, etc.)  
**Federation Authority**: Library  
**Contract Schemas**: `Library/contracts/capabilities/*.schema.json`
