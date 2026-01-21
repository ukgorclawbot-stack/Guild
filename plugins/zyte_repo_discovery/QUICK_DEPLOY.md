# Quick Deployment Checklist

## Pre-Deployment (5 minutes)

### 1. Get Zyte API Key
```
1. Visit: https://app.zyte.com/
2. Sign up or log in
3. Go to Account → API keys
4. Copy your API key
```

### 2. Add to .env
```
# In project root, edit or create .env:
ZYTE_API_KEY=<your_key_here>

# Optional (for Linear integration):
LINEAR_API_KEY=<optional_key>
LINEAR_TEAM_ID=<optional_team_id>
```

### 3. Verify Configuration
```bash
# Windows:
plugins\zyte_repo_discovery\SETUP.bat

# Linux/Mac:
bash plugins/zyte_repo_discovery/SETUP.sh
```

### 4. Test Dependencies
```bash
pip install -r plugins/zyte_repo_discovery/requirements.txt
```

---

## Deployment (5 minutes)

### Option A: Run Example First
```bash
# Test the plugin works before Hub integration
python plugins/zyte_repo_discovery/examples/discover_automation_repos.py
```

### Option B: Start Hub (Auto-loads Plugin)
```bash
# Plugin automatically registers on startup
python hub.py

# Check logs for:
# "✓ Zyte Repository Discovery plugin registered"
```

### Option C: Verify Manual Integration
The plugin registration has been added to `core/main.py`:

```python
async def _register_plugins(hub: ManagerHub) -> None:
    """Register all available plugins with the Hub."""
    try:
        from plugins.zyte_repo_discovery import register as register_zyte
        await register_zyte(hub)
        logger.info("✓ Zyte Repository Discovery plugin registered")
    except ImportError:
        logger.warning("Zyte plugin not found (optional); skipping registration")
```

This happens automatically when Hub starts.

---

## Post-Deployment (Verification)

### 1. Check Logs
```bash
# Real-time logs
tail -f logs/zyte_plugin.log

# Or check Hub startup logs for:
# "✓ Zyte Repository Discovery plugin registered"
```

### 2. Verify Commands Registered
```python
# In Python:
from core.managers import ManagerHub
hub = ManagerHub.create()
commands = hub.get_available_commands()
print([c for c in commands if 'zyte' in c.lower()])

# Should show:
# ['discover_repositories', 'analyze_repositories', 'export_analysis', 'get_cached_results']
```

### 3. Test Health Checks
```python
# In Python:
service = RepositoryDiscoveryService(config)
is_healthy = await service.health_check_zyte()
print(f"Zyte connected: {is_healthy}")
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `ImportError: No module named 'zyte_api'` | Run `pip install -r plugins/zyte_repo_discovery/requirements.txt` |
| `401 Unauthorized` | Check ZYTE_API_KEY in .env |
| `Plugin not found` | Ensure plugin directory at `plugins/zyte_repo_discovery/` |
| `Cache DB locked` | Delete `artifacts/zyte_discovery.db` and restart |
| `ModuleNotFoundError: No module named 'plugins.zyte_repo_discovery'` | Verify `__init__.py` exists in plugin directory |

---

## Next Steps

### For Users
1. ✅ Verify plugin loads (check logs)
2. ✅ Run discovery: `python plugins/zyte_repo_discovery/examples/discover_automation_repos.py`
3. ✅ Review results in `artifacts/repo_candidates.json`

### For Integration
1. ✅ Plugin auto-registers with Hub (done in `core/main.py`)
2. ✅ Commands available via Hub API
3. ✅ Events emitted to Hub event bus
4. ✅ Health checks running every 30 min

### For Customization
1. See [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md) - Extending section
2. Adjust scoring weights in `config.schema.json`
3. Add custom classifiers in `core/repo_analyzer.py`

---

## Deployment Commands

```bash
# Complete setup
bash plugins/zyte_repo_discovery/SETUP.sh              # Linux/Mac
plugins\zyte_repo_discovery\SETUP.bat                  # Windows

# Install only
pip install -r plugins/zyte_repo_discovery/requirements.txt

# Test only
python plugins/zyte_repo_discovery/examples/discover_automation_repos.py

# Start Hub (auto-loads plugin)
python hub.py

# Check plugin in Hub
python -c "from plugins.zyte_repo_discovery import register; print('✓ Plugin found')"
```

---

## Deployment Status

✅ **Code**: Production-ready  
✅ **Documentation**: Complete  
✅ **Hub Integration**: Added to `core/main.py`  
✅ **Dependencies**: Pinned in `requirements.txt`  
✅ **Setup Scripts**: Ready (SETUP.bat, SETUP.sh)  

**Ready for deployment!**

---

**Date**: 2025  
**Status**: Deployment Ready
