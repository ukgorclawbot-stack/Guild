# Critical Integration Guide
## Top 3 Plugins to Integrate First

This guide covers the three highest-priority plugins identified from OpenCode sandbox analysis. These are the most valuable improvements that can be integrated with LOW RISK.

---

## 1. zyte_repo_discovery - HIGHEST PRIORITY

### Overview
Complete implementation of repository discovery system with GitHub scraping and Zyte integration.

### Current State (Main Codebase)
- **Location:** plugins/zyte_repo_discovery/
- **Files:** 2 (aas-plugin.json, requirements.txt)
- **Size:** 5KB
- **Status:** Stub only

### Target State (from eager-knight)
- **Location:** eager-knight/plugins/zyte_repo_discovery/
- **Files:** 22 complete implementation files
- **Size:** 142KB
- **Structure:**
  ```
  zyte_repo_discovery/
  ├── __init__.py                              (2.0KB)
  ├── aas-plugin.json                          (5.4KB)
  ├── config.schema.json                       (6.3KB)
  ├── requirements.txt
  ├── README.md                                (7.3KB)
  ├── MIGRATION_GUIDE.md
  ├── IMPLEMENTATION_SUMMARY.md                (12KB)
  ├── INTEGRATION_GUIDE.md                     (11KB)
  ├── QUICK_DEPLOY.md
  ├── DEPLOYMENT_CHECKLIST.md
  ├── DEPLOYMENT_COMPLETE.md
  ├── STATUS.md                                (13KB)
  ├── INDEX.md
  ├── 00_START_HERE.txt
  ├── SETUP.sh                                 (2.7KB)
  ├── SETUP.bat                                (2.2KB)
  ├── core/
  │   ├── __init__.py
  │   ├── github_scraper.py                    (4.2KB)
  │   ├── repo_analyzer.py                     (8.2KB)
  │   └── zyte_client.py                       (3.3KB)
  ├── services/
  │   ├── __init__.py
  │   ├── discovery.py                         (13KB)
  │   └── cache.py                             (12KB)
  ├── models/
  │   ├── __init__.py
  │   └── repo.py                              (6.0KB)
  └── examples/
      └── discover_automation_repos.py         (3.0KB)
  ```

### Why This is Critical
- **Business Value:** Automatically discover automation-relevant GitHub repositories
- **Current Gap:** No implementation at all
- **Integration Risk:** LOW - Completely new module, no conflicts
- **Dependencies:** requests, beautifulsoup4, zyte-api
- **ROI:** High - Direct value for repo discovery capabilities

### Integration Steps

#### Step 1: Copy All Files
```bash
cp -r /c/Users/aarog/.local/share/opencode/worktree/a962f36b10b5f1d2fa29d3fdcd30167e59daea91/eager-knight/plugins/zyte_repo_discovery/* \
      plugins/zyte_repo_discovery/
```

#### Step 2: Review Documentation
1. Read `00_START_HERE.txt` - Quick orientation
2. Read `IMPLEMENTATION_SUMMARY.md` - What was implemented
3. Read `INTEGRATION_GUIDE.md` - How to integrate
4. Read `QUICK_DEPLOY.md` - Deployment checklist

#### Step 3: Install Dependencies
```bash
pip install -r plugins/zyte_repo_discovery/requirements.txt
```

#### Step 4: Configure
1. Update config.schema.json for your environment
2. Set Zyte API credentials if needed
3. Configure GitHub token (if rate limiting)

#### Step 5: Test
```python
from plugins.zyte_repo_discovery.services.discovery import DiscoveryService

service = DiscoveryService()
results = await service.discover_repos("automation framework")
print(results)
```

#### Step 6: Validate Plugin Registration
- Check that aas-plugin.json is correct
- Run plugin discovery
- Verify in plugin list

### Files to Review Before Integration
- **MUST READ:** IMPLEMENTATION_SUMMARY.md, INTEGRATION_GUIDE.md
- **SHOULD READ:** core/repo_analyzer.py, services/discovery.py
- **CONFIG:** config.schema.json

### Estimated Time
- Copy + Review: 30 minutes
- Setup: 30 minutes
- Testing: 1 hour
- **Total: 2 hours**

---

## 2. home_assistant - CRITICAL

### Overview
Complete Home Assistant smart home integration with support for multiple adapters (Zwave, KNX, MQTT).

### Current State (Main Codebase)
- **Location:** plugins/home_assistant/
- **Files:** 3 (minimal: aas-plugin.json, MIGRATION_GUIDE.md, manifest.json)
- **Size:** 1KB
- **Status:** Stub only

### Target State (from eager-knight)
- **Files:** 7 complete implementation
- **Size:** 69KB
- **Structure:**
  ```
  home_assistant/
  ├── __init__.py
  ├── aas-plugin.json                          (Updated)
  ├── manifest.json                            (Updated)
  ├── MIGRATION_GUIDE.md
  ├── enhanced_home_assistant.py               (47KB) - MAIN FILE
  ├── plugin.py                                (18KB)
  ├── adapter.py                               (2.5KB)
  └── connector.py                             (1.6KB)
  ```

### What's New

#### enhanced_home_assistant.py (47KB)
Complete Home Assistant integration including:
- Entity management
- Device discovery and pairing
- Service call execution
- Event streaming
- Multiple adapter support
- Error recovery and retry logic
- State synchronization
- Automation support

#### plugin.py (18KB)
Plugin interface providing:
- Command handling
- Configuration management
- Lifecycle management
- Error handling

#### adapter.py (2.5KB)
Adapter pattern implementation for different backends

#### connector.py (1.6KB)
Connection management and communication

### Why This is Critical
- **Business Value:** Complete smart home automation (lights, switches, devices, automations)
- **Current Gap:** No actual implementation
- **Integration Risk:** LOW - Well-structured, isolated
- **Dependencies:** homeassistant-api, websockets, async
- **ROI:** High - Enables home automation use cases

### Integration Steps

#### Step 1: Copy Files
```bash
cp /c/Users/aarog/.local/share/opencode/worktree/a962f36b10b5f1d2fa29d3fdcd30167e59daea91/eager-knight/plugins/home_assistant/* \
    plugins/home_assistant/
```

#### Step 2: Install Dependencies
```bash
pip install homeassistant-api websockets aiohttp
```

#### Step 3: Review Code
1. Read enhanced_home_assistant.py (47KB) - Understand architecture
2. Understand adapter pattern
3. Check plugin.py for interface

#### Step 4: Configure
1. Update aas-plugin.json with:
   - Home Assistant URL
   - API token
   - Entity filter patterns
   - Adapter configurations (Zwave, KNX, MQTT)

2. Example configuration:
```json
{
  "home_assistant_url": "http://localhost:8123",
  "access_token": "YOUR_TOKEN",
  "adapters": {
    "zwave": { "enabled": true },
    "mqtt": { "enabled": true, "broker": "localhost" },
    "knx": { "enabled": false }
  }
}
```

#### Step 5: Test
```python
from plugins.home_assistant.enhanced_home_assistant import HomeAssistantIntegration

ha = HomeAssistantIntegration()
await ha.connect()
await ha.discover_devices()
lights = await ha.get_entities("light")
print(f"Found {len(lights)} lights")
```

#### Step 6: Validate
- Test device discovery
- Test entity state reading
- Test service calls (turn on/off)
- Test event listening

### Files to Review
- **MUST READ:** enhanced_home_assistant.py (main logic)
- **SHOULD READ:** plugin.py (interface), MIGRATION_GUIDE.md
- **CONFIG:** aas-plugin.json

### Dependencies
- homeassistant-api
- websockets
- aiohttp
- async-timeout

### Estimated Time
- Copy + Review: 1 hour
- Setup: 30 minutes
- Testing: 1 hour
- **Total: 2.5 hours**

---

## 3. autoscrap_mimic - CRITICAL

### Overview
Advanced web scraping with Merlin multi-model AI integration for content classification, entity extraction, and semantic analysis.

### Current State (Main Codebase)
- **Location:** plugins/autoscrap_mimic/
- **Files:** 5 (basic files only)
- **Size:** 5KB
- **Status:** Minimal implementation

### Target State (from eager-knight)
- **Files:** 8 complete implementation
- **Size:** 46KB
- **Structure:**
  ```
  autoscrap_mimic/
  ├── __init__.py                              (759B)
  ├── aas-plugin.json                          (3.6KB)
  ├── manifest.json                            (508B)
  ├── git_integration.json                     (275B)
  ├── MIGRATION_GUIDE.md                       (630B)
  ├── README.md                                (8.1KB)
  ├── plugin.py                                (3.3KB)
  └── enhanced_autoscrap.py                    (30KB) - MAIN FILE
  ```

### What's New
