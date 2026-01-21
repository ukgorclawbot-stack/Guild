# Zyte Repository Discovery Plugin - Integration Guide

## Quick Start

### 1. Installation & Configuration

```bash
# Install plugin dependencies
pip install -r plugins/zyte_repo_discovery/requirements.txt

# Or individual packages
pip install zyte-api requests beautifulsoup4 pygithub sqlalchemy pydantic loguru
```

**Configuration in `.env`:**
```
# Required
ZYTE_API_KEY=<your_zyte_api_key>

# Optional
ZYTE_HEADLESS_BROWSER=false
ZYTE_TIMEOUT=30
ZYTE_RETRIES=3

# Optional: Linear integration for issue auto-creation
LINEAR_API_KEY=<optional_linear_key>
LINEAR_TEAM_ID=<optional_team_id>
```

### 2. Plugin Registration

The plugin auto-registers with AAS Hub on startup. In `core/main.py`, it should be discovered and loaded:

```python
# core/main.py
from plugins.zyte_repo_discovery import register

# During Hub initialization
await register(hub)
```

### 3. Basic Discovery Usage

```python
import asyncio
from core.ipc.bridge import BridgeService  # Or use directly from service

async def discover_repos():
    service = RepositoryDiscoveryService(config)
    
    # Discover automation repos
    repos = await service.discover(
        language="python",
        topics=["automation"],
        min_stars=50
    )
    
    print(f"Found {len(repos)} repos")
```

---

## Architecture & Design Decisions

### Why Zyte?
- **Ban-resistant**: Uses rotating IPs, handles rate limits
- **JavaScript rendering**: Can scrape dynamic content (optional)
- **Reliability**: 15+ years in production, 5+ trillion pages scraped
- **Cost-effective**: Pay per request, no subscription
- **GitHub-friendly**: Specifically optimized for GitHub scraping

### Why Heuristic Scoring (vs. ML)?
- **Transparency**: Users can understand why repos are ranked
- **No training data**: No labeled dataset of "good" repos for AAS
- **Determinism**: Same repo always gets same score
- **Lightweight**: No model inference latency

### Discovery Architecture

```
GitHub Search API
    ↓
[Filter & Prioritize]
    ↓
Zyte Scraper (fetch pages, extract metadata)
    ↓
[Parse: dependencies, docs, tests, CI]
    ↓
Repository Analyzer
    ├─ Classification (keywords → category)
    ├─ Scoring (5 factors weighted)
    └─ Recommendations (use case suggestions)
    ↓
Cache Layer (SQLite)
    ↓
Export (JSON) or Linear Integration (auto-issues)
```

### Scoring Logic

**5 Independent Factors:**

1. **Code Quality (25%)**: Language heuristics + documentation
   - Python +0.2 (native to AAS)
   - TypeScript +0.1 (frontend tooling)
   - Has README +0.15
   - Has tests +0.2
   - Has CI config +0.15

2. **Maturity (20%)**: Project stability indicators
   - Has license +0.3
   - Stars (logarithmic scale)
   - "production-ready" in description +0.2
   - Recent activity (within 6 months) +0.1

3. **Synergy (30%)**: AAS fit
   - Automation category +0.4
   - Integration category +0.3
   - Backend/learning categories +0.2
   - Topics match AAS keywords +0.2

4. **Repurpose Cost (15%)**: Effort to integrate
   - Pure Python +0.2 (highest score)
   - JavaScript/TypeScript +0.1
   - 1-5 dependencies +0.3
   - 6-20 dependencies +0.1
   - >20 dependencies -0.2 (penalty)

5. **Dependency Health (10%)**: Risk assessment
   - <5 deps +0.3
   - 5-20 deps +0.1
   - >20 deps -0.1 (penalty)
   - Popular deps (pip downloads) +0.1

**Final Score**: Weighted average of 5 factors (0-1 scale)

**Interpretation:**
- **≥0.80**: "Excellent fit" → Immediate integration candidate
- **≥0.60**: "Good fit" → Worth exploring
- **≥0.40**: "Potential" → Monitor or detailed review needed
- **<0.40**: "Not recommended" → May require significant refactoring

---

## Usage Patterns

### Pattern 1: One-Off Discovery
```python
# Quick scan for repos matching criteria
repos = await service.discover(
    language="python",
    topics=["task-automation"],
    min_stars=100
)

# Top candidates
high_potential = [r for r in analysis_results if r.fit_score >= 0.75]
print(f"Found {len(high_potential)} integration candidates")
```

### Pattern 2: Scheduled Analysis
```python
# Run discovery on schedule (e.g., weekly via HandoffManager)
# Register with AAS scheduled tasks
await handoff.schedule_task(
    task_id="zyte_weekly_scan",
    interval_hours=168,  # Weekly
    handler=service.discover,
    kwargs={"language": "python", "topics": ["automation"]}
)
```

### Pattern 3: Linear Integration
```python
# Auto-create Linear issues for high-potential repos
await service.discover_and_sync_to_linear(
    language="python",
    min_fit_score=0.75,
    create_issues=True,
    project_id="AAS-123"
)
```

### Pattern 4: Bulk Export
```python
# Export all analyzed repos for human review
results = await service.analyze_repos(repos)
await service.export_analysis(
    results,
    format_type="json",
    destination="artifacts/candidate_repos.json"
)

# Or export filtered by category
automation_repos = [r for r in results if r.category == "AUTOMATION"]
await service.export_analysis(automation_repos, ...)
```

---

## Configuration Reference

### Zyte Section
```json
{
  "zyte_repo_discovery.zyte": {
    "api_key": "${ZYTE_API_KEY}",
    "timeout": 30,
    "retries": 3,
    "headless_browser": false,
    "proxy_enabled": false
  }
}
```

**timeout**: HTTP request timeout in seconds
**retries**: Max attempts with exponential backoff
**headless_browser**: Enable JavaScript rendering (slower, higher cost)
**proxy_enabled**: Use Zyte proxy mode instead of API

### Analysis Weights
```json
{
  "zyte_repo_discovery.analysis": {
    "fit_score_weights": {
      "code_quality": 0.25,
      "maturity": 0.20,
      "synergy": 0.30,
      "repurpose_cost": 0.15,
      "dependencies": 0.10
    }
  }
}
```

Adjust weights to prioritize factors (must sum to 1.0):
- Increase `synergy` to prefer repos closer to AAS mission
- Increase `repurpose_cost` to prefer simpler codebases
- Decrease `dependencies` to allow complex repos

### Caching
```json
{
  "zyte_repo_discovery.caching": {
    "db_path": "artifacts/zyte_discovery.db",
    "cache_ttl_days": 30,
    "auto_cleanup": true
  }
}
```

- Results older than `cache_ttl_days` are marked invalid
- `auto_cleanup=true` deletes invalid entries periodically

### Linear Integration (Optional)
```json
{
  "zyte_repo_discovery.linear": {
    "api_key": "${LINEAR_API_KEY}",
    "team_id": "AAS",
    "project_id": "AAS-DISCOVERY",
    "min_fit_score": 0.75,
    "auto_create_issues": false
  }
}
```

---

## Extending the Plugin

### Add Custom Classification
Edit `core/repo_analyzer.py` → `_classify_repo()`:

```python
def _classify_repo(self, repo: Repository) -> RepoCategory:
    text = f"{repo.description} {' '.join(repo.topics)}".lower()
    
    # Add custom keyword mapping
    if any(kw in text for kw in ["my_custom_domain", "specific_pattern"]):
        return RepoCategory.CUSTOM_CATEGORY
    
    # ... rest of logic
```

### Add Custom Scoring Factor
Edit `core/repo_analyzer.py` → `analyze()`:

```python
def analyze(self, repo: Repository) -> AnalysisResult:
    # ... existing factors ...
    
    # New factor: Community engagement
    engagement_score = self._score_community_engagement(repo)
    
    # Reweight to include new factor
    weights = {
        "code_quality": 0.20,
        "maturity": 0.15,
        "synergy": 0.25,
        "repurpose_cost": 0.15,
        "dependencies": 0.10,
        "engagement": 0.15,  # New
    }
    
    fit_score = sum(
        score * weight
        for score, weight in zip(scores, weights.values())
    )
    # ... rest
```

### Add Custom Scraper
Create `core/custom_scraper.py` for non-GitHub platforms:

```python
from core.zyte_client import ZyteClient

class CustomPlatformScraper:
    def __init__(self, zyte_client: ZyteClient):
        self.zyte = zyte_client
    
    async def scrape_repos(self, platform: str) -> List[Repository]:
        # Zyte scrapes, you parse
        html = await self.zyte.get_html(f"https://{platform}/repos")
        # ... parse logic ...
        return repos
```

---

## Monitoring & Debugging

### Health Checks
```python
# Check Zyte connectivity
is_healthy = await service.health_check_zyte()

# Check GitHub API access
is_github_ok = await service.health_check_github()

# Check cache DB
is_cache_ok = await service.health_check_cache()
```

### Logging
All operations logged via `loguru`. Set log level in `core/main.py`:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Common Issues

| Issue | Solution |
|-------|----------|
| `401 Unauthorized on Zyte` | Check ZYTE_API_KEY in .env |
| `Rate limited by GitHub` | Use Zyte API key (bypasses GitHub rate limit) |
| `Empty dependency lists` | Enable `headless_browser=true` for JS-rendered pages |
| `Cache DB locked` | Close other sessions; or delete .db file to rebuild |
| `Slow classification` | Reduce `limit` parameter; use cached results from `get_cached_analysis_results()` |

---

## Performance Notes

- **Discovery**: ~5 repos/min with Zyte (network latency dominated)
- **Analysis**: ~50 repos/sec (CPU-bound, heuristic scoring)
- **Cache hits**: ~1000x faster (direct DB query)
- **Memory**: ~2MB per 100 repos in cache

**Optimization tips:**
1. Use `get_cached_analysis_results()` before running full discovery
2. Batch discoveries by topic to reduce redundant fetches
3. Set `cache_ttl_days=30+` for stable repos
4. Run discovery during off-peak hours (e.g., overnight via cron)

---

## Next Steps

1. **Load credentials** (.env) and verify `health_check_zyte()` passes
2. **Run example**: `python plugins/zyte_repo_discovery/examples/discover_automation_repos.py`
3. **Review candidates** in `artifacts/repo_candidates.json`
4. **Create Linear issues** (if enabled) or manual review
5. **Iterate** on scoring weights based on findings

---

## Support & Debugging

For issues, check:
1. `logs/zyte_plugin.log` (plugin-specific logs)
2. `.env` configuration (all required keys present?)
3. Network connectivity (can reach GitHub/Zyte?)
4. SQLite database (not corrupted; try `cache.clear_cache()`)

Contact: See AGENTS.md for internal handoff protocols.
