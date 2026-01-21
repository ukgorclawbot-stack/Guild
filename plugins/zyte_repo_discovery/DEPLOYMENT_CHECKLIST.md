# Zyte Plugin Deployment Checklist

## Pre-Deployment Verification

- [ ] All files created and present
  - [x] README.md
  - [x] INTEGRATION_GUIDE.md
  - [x] IMPLEMENTATION_SUMMARY.md
  - [x] aas-plugin.json (manifest)
  - [x] config.schema.json
  - [x] requirements.txt
  - [x] __init__.py (entry point)
  - [x] core/zyte_client.py
  - [x] core/github_scraper.py
  - [x] core/repo_analyzer.py
  - [x] models/repo.py
  - [x] services/discovery.py
  - [x] services/cache.py
  - [x] examples/discover_automation_repos.py

- [ ] Configuration
  - [ ] ZYTE_API_KEY acquired from https://app.zyte.com/
  - [ ] API key added to .env
  - [ ] config.yaml updated with plugin section (optional)
  - [ ] .gitignore includes .env (verify no secrets in git)

- [ ] Dependencies
  - [ ] requirements.txt pinned to specific versions
  - [ ] All packages tested on Python 3.9+
  - [ ] Optional: SQLAlchemy installed for caching

## Integration Steps

### Step 1: Install Dependencies
```bash
# From workspace root
pip install -r plugins/zyte_repo_discovery/requirements.txt
```

### Step 2: Verify Zyte Connection
```python
from plugins.zyte_repo_discovery.core.zyte_client import ZyteClient
import asyncio

async def test():
    client = ZyteClient(api_key="YOUR_KEY")
    result = await client.health_check()
    print(f"Zyte connected: {result}")

asyncio.run(test())
```

### Step 3: Register with Hub
Edit `core/main.py`:
```python
from plugins.zyte_repo_discovery import register

async def main():
    # ... existing setup ...
    
    # Register Zyte plugin
    await register(hub)
    
    # ... rest of hub initialization ...
```

### Step 4: Test Discovery
```bash
# Run example (requires ZYTE_API_KEY in env)
python plugins/zyte_repo_discovery/examples/discover_automation_repos.py
```

### Step 5: Schedule (Optional)
In `config.yaml`:
```yaml
plugins:
  zyte_repo_discovery:
    enabled: true
    schedule:
      discovery:
        frequency: "weekly"  # or "daily", "monthly"
        criteria:
          language: "python"
          topics: ["automation", "orchestration"]
          min_stars: 50
      notifications:
        high_potential_score_threshold: 0.75
```

## Testing Checklist

- [ ] Health checks pass
  - [ ] `health_check_zyte()` returns True
  - [ ] `health_check_github()` returns True (if using GitHub API directly)
  - [ ] Cache DB initializes without errors

- [ ] Basic discovery works
  - [ ] `discover()` returns repository list
  - [ ] Metadata extracted correctly (language, topics, etc.)
  - [ ] Dependency parsing succeeds

- [ ] Analysis produces results
  - [ ] `analyze_repos()` completes without errors
  - [ ] Fit scores between 0-1
  - [ ] Categories assigned correctly
  - [ ] Recommendations generated

- [ ] Caching works
  - [ ] `save_repository()` stores to SQLite
  - [ ] `get_cached_repositories()` retrieves results
  - [ ] TTL enforcement works (old entries marked invalid)
  - [ ] Cache cleanup removes expired entries

- [ ] Export functions
  - [ ] JSON export creates valid file
  - [ ] Destination paths writable
  - [ ] No data loss in serialization

- [ ] Linear integration (if enabled)
  - [ ] `discover_and_sync_to_linear()` creates issues
  - [ ] Issues tagged with category and fit_score
  - [ ] Links to repository URL included

## Performance Baselines

Record baseline metrics after first full run:

| Metric | Baseline | Target |
|--------|----------|--------|
| Discovery (10 repos) | _____ | <5 min |
| Analysis (100 repos) | _____ | <2 sec |
| Cache query | _____ | <10ms |
| Memory per 100 repos | _____ | <2MB |

## Rollback Plan

If issues occur:

1. **Plugin won't load**: Remove plugin from `core/main.py` registration
2. **Zyte connection fails**: Check API key, network connectivity
3. **Cache corruption**: Delete `artifacts/zyte_discovery.db`, rebuild from scratch
4. **Performance degradation**: Reduce `limit` parameter, use cached results only

## Production Readiness Checklist

- [ ] Error handling tested (bad API keys, network failures, malformed HTML)
- [ ] Logging configured and tested
- [ ] Memory usage monitored (no unbounded growth)
- [ ] Rate limiting respected (Zyte quotas not exceeded)
- [ ] Secrets not logged or exposed in errors
- [ ] Code reviewed for security issues
- [ ] Unit tests passing (if implemented)
- [ ] Documentation complete and tested
- [ ] Backup/restore procedure documented (cache recovery)

## Deployment Commands

```bash
# Install & verify
pip install -r plugins/zyte_repo_discovery/requirements.txt

# Run example
python plugins/zyte_repo_discovery/examples/discover_automation_repos.py

# Start AAS Hub (will auto-register plugin)
python hub.py

# Check logs
tail -f logs/zyte_plugin.log

# Query cache directly (if needed)
sqlite3 artifacts/zyte_discovery.db "SELECT full_name, fit_score FROM analysis_results ORDER BY fit_score DESC LIMIT 10;"
```

## Post-Deployment

- [ ] Monitor logs for errors in first 24h
- [ ] Verify scheduled discovery runs (if enabled)
- [ ] Review discovered repositories manually
- [ ] Adjust scoring weights if necessary
- [ ] Document any customizations
- [ ] Set up alerts for plugin failures

## Maintenance

**Weekly**:
- [ ] Review discovered high-potential repos
- [ ] Check cache hit rate
- [ ] Verify no Zyte API quota overages

**Monthly**:
- [ ] Clean up invalidated cache entries
- [ ] Review scoring weights effectiveness
- [ ] Update documentation if needed
- [ ] Check for dependency updates

**Quarterly**:
- [ ] Full cache rebuild (clear and rediscover)
- [ ] Security audit of stored data
- [ ] Performance optimization review

## Contact & Support

For issues:
1. Check [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md) troubleshooting section
2. Review logs: `logs/zyte_plugin.log`
3. Verify .env configuration
4. Test connectivity: `python -c "from plugins.zyte_repo_discovery.core.zyte_client import ZyteClient"`

---

**Deployment Status**: Ready for integration  
**Last Updated**: 2025  
**Tested By**: [Awaiting first deployment]
