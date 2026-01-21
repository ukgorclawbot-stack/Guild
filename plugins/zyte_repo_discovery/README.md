# Zyte Repository Discovery Plugin

## Overview

This plugin enables AAS to discover, scrape, and analyze GitHub repositories suitable for plugin development and repurposing. It leverages **Zyte API** for intelligent web scraping and includes AI-powered repo classification and fit analysis.

## Features

- **Repository Discovery**: Search GitHub using advanced queries (language, stars, license, topics)
- **Zyte-Powered Scraping**: Use Zyte API for reliable, ban-resistant scraping of GitHub repos
- **Repo Analysis**: Extract metadata, dependencies, structure, and code patterns
- **Classification Engine**: Categorize repos by use case (automation, integration, UI, backend, etc.)
- **Fit Scoring**: AI-driven scoring to identify repos best suited for AAS integration
- **Integration Recommendations**: Generate actionable recommendations for repo repurposing
- **Database Caching**: Store discovered repos for historical analysis and trend tracking

## Architecture

```
zyte_repo_discovery/
├── README.md
├── aas-plugin.json          # Plugin manifest
├── config.schema.json       # Configuration schema
├── __init__.py              # Plugin entry point
├── core/
│   ├── __init__.py
│   ├── zyte_client.py       # Zyte API wrapper
│   ├── github_scraper.py    # GitHub-specific scraping logic
│   ├── repo_analyzer.py     # Repository analysis engine
│   └── classifier.py        # ML/AI-based repo classification
├── models/
│   ├── __init__.py
│   ├── repo.py              # Repository data models
│   ├── analysis.py          # Analysis result models
│   └── recommendations.py   # Recommendation models
├── services/
│   ├── __init__.py
│   ├── discovery.py         # Discovery service (orchestrator)
│   ├── cache.py             # Database/cache management
│   └── evaluator.py         # Fit scoring & recommendations
├── integrations/
│   ├── __init__.py
│   ├── github_api.py        # GitHub REST API integration
│   └── linear_sync.py       # Linear issue creation for candidates
└── examples/
    └── discover_automation_repos.py
```

## Configuration

Create a config in AAS environment:

```yaml
zyte_repo_discovery:
  enabled: true
  zyte:
    api_key: ${ZYTE_API_KEY}           # From .env
    use_headless_browser: false        # Set true for JS-heavy sites
    timeout: 30
    retries: 3
  
  github:
    search_queries:
      - "language:python stars:>100 topic:automation"
      - "language:python stars:>50 topic:integration"
      - "language:python stars:>50 topic:web-scraping"
    per_page: 50
    max_pages: 5
  
  analysis:
    extract_dependencies: true
    extract_structure: true
    extract_patterns: true
    ai_classification: true
  
  caching:
    db_path: "artifacts/zyte_discovery.db"
    cache_ttl_days: 30
    auto_cleanup: true
```

## Usage Examples

### Basic Discovery

```python
from plugins.zyte_repo_discovery import RepositoryDiscoveryService

service = RepositoryDiscoveryService(config)

# Discover Python automation repos
repos = service.discover(
    language="python",
    topics=["automation", "orchestration"],
    min_stars=50,
    limit=20
)

for repo in repos:
    print(f"{repo.full_name}: {repo.fit_score}")
```

### Advanced Analysis & Scoring

```python
# Get detailed analysis with recommendations
analysis = service.analyze_repos(repos, include_recommendations=True)

for result in analysis:
    print(f"\n{result.repo.full_name}")
    print(f"  Fit Score: {result.fit_score}")
    print(f"  Category: {result.category}")
    print(f"  Use Case: {result.suggested_use_case}")
    print(f"  Integration Path: {result.integration_recommendation}")
```

### Filter & Export

```python
# Filter by fit score threshold
high_potential = [r for r in analysis if r.fit_score >= 0.75]

# Export to JSON for review
service.export_analysis(high_potential, "artifacts/repo_candidates.json")

# Create Linear issues for top candidates
service.create_linear_issues(
    high_potential[:5],
    team_id="AAS",
    project_id="AAS-EXPANSION"
)
```

## Key Components

### Zyte Client

Wraps Zyte API with:
- Automatic retry logic
- Rate limiting
- Request caching
- Error handling

### GitHub Scraper

- Scrapes repo metadata, README, structure
- Extracts `package.json`, `requirements.txt`, `setup.py`
- Parses code patterns using AST
- Detects license type

### Repo Analyzer

Multi-stage analysis:
1. **Metadata Extraction**: Description, stats, license, topics
2. **Dependency Analysis**: What packages/frameworks does it use?
3. **Code Pattern Recognition**: Design patterns, architecture
4. **Structure Analysis**: Module layout, entry points, test coverage

### Classification Engine

Uses heuristics and optional AI to classify repos as:
- **Automation/Orchestration**: Task runners, workflow engines
- **Integration/Connector**: API clients, service bridges
- **UI/Dashboard**: Frontend frameworks, visualization
- **Backend/Services**: APIs, microservices, backends
- **Data Processing**: ETL, analytics, pipelines
- **Learning/Examples**: Educational, boilerplate, templates

### Fit Scorer

Scores repos on fit for AAS plugins (0-1 scale):
- **Code Quality**: Documentation, tests, activity
- **Maturity**: Versioning, stability, community
- **Synergy**: How well does it complement AAS?
- **Repurpose Cost**: Effort to adapt as a plugin
- **Dependencies**: External dependencies, conflicts

## Workflow

### Recommended Workflow for Plugin Expansion

1. **Discovery Phase** (automated weekly)
   - Run discovery service to find candidate repos
   - Analyze and score them
   - Store in artifact cache

2. **Review Phase** (manual)
   - Review high-potential candidates (score >= 0.75)
   - Create Linear issues for promising repos
   - Add team comments/notes

3. **Assessment Phase** (detailed analysis)
   - Run in-depth code analysis on selected repos
   - Evaluate integration complexity
   - Estimate time to plugin conversion

4. **Integration Phase** (development)
   - Clone repo as template
   - Adapt code to AAS plugin SDK
   - Test and iterate

## Future Enhancements

- **ML Model Training**: Fine-tune fit scorer on historical plugin successes
- **Similarity Search**: Find repos similar to a reference plugin
- **Trend Analysis**: Track emerging libraries/patterns
- **Automated Adapter Generation**: Use LLMs to generate plugin boilerplate
- **Dependency Resolution**: Detect/resolve conflicts before integration
- **License Compliance**: Automated license checking and compatibility matrix

## Dependencies

- `zyte-api` – Web scraping (requires paid account or free tier)
- `requests` – HTTP client
- `beautifulsoup4` – HTML parsing (fallback)
- `pygithub` – GitHub API wrapper (optional, for metadata)
- `sqlalchemy` – ORM for caching
- `pydantic` – Data validation
- `loguru` – Logging

## Configuration Schema

See `config.schema.json` for full validation schema.

## License

MIT (Same as AAS)

## Support

For issues or feature requests, see the AAS issue tracker.
