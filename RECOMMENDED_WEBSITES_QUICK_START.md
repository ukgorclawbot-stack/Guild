# Quick Start: Adding Recommended Websites

**Status**: Ready to implement  
**Time Required**: 5-30 minutes  
**Complexity**: Low to Medium  

## The Best Location

### PRIMARY RECOMMENDATION: `Library/seeds/recommended_websites.jsonl`

**Why**: 
- Automatically integrated with the discovery pipeline
- No code changes needed
- Follows existing conventions
- Feeds into unified knowledge management

**Path**: `C:\Dev Library\AaroneousAutomationSuite\Library\seeds\recommended_websites.jsonl`

---

## Step 1: Create the File

Create a new file at:
```
C:\Dev Library\AaroneousAutomationSuite\Library\seeds\recommended_websites.jsonl
```

---

## Step 2: Add Website Entries

Use JSONL format (one JSON object per line):

```jsonl
{"topic": "Recommended: SRE Golden Signals", "type": "rss", "url": "https://sre.google/sre-book/monitoring-distributed-systems/", "priority": 1}
{"topic": "Recommended: AWS Well-Architected Framework", "type": "rss", "url": "https://aws.amazon.com/blogs/architecture/feed/", "priority": 2}
{"topic": "Recommended: Docker Best Practices", "type": "github_search", "query": "docker best practices production", "priority": 3}
{"topic": "Recommended: Kubernetes Security", "type": "rss", "url": "https://kubernetes.io/blog/feed.xml", "priority": 4}
{"topic": "Recommended: Vector Database Guide", "type": "github_search", "query": "vector database optimization", "priority": 5}
```

---

## Step 3: Verify Integration

Run the discovery pipeline:

```bash
cd C:\Dev Library\AaroneousAutomationSuite

# Test offline (no API calls)
python3 Library/scripts/aas_discovery.py run --profile public --out ./test_discovery

# Check results
ls test_discovery/
```

---

## Step 4 (Optional): Create Documentation

Add rationale and context in:
```
C:\Dev Library\AaroneousAutomationSuite\Library\docs\research\RECOMMENDED_WEBSITES_REGISTRY.md
```

Format:
```markdown
# Recommended Websites Registry

## DevOps & SRE

### SRE Golden Signals
- **URL**: https://sre.google/sre-book/monitoring-distributed-systems/
- **Priority**: 1 (Critical)
- **Why**: Foundational monitoring and incident response patterns
- **Coverage**: Metrics, alerting, incident response, post-mortems

## Cloud Platforms

### AWS Well-Architected Framework
...
```

---

## Available Collector Types

| Type | Purpose | Example |
|------|---------|---------|
| `rss` | RSS/Atom feeds | Website blog feeds, documentation feeds |
| `github_search` | GitHub search queries | Research papers, code examples, best practices |
| `github_trending` | GitHub trending repositories | Popular open-source projects |
| `local_fixture` | Offline test data | Testing without live API calls |

---

## Example Seeds by Category

### DevOps & Operations
```jsonl
{"topic": "Recommended: Incident Response Best Practices", "type": "github_search", "query": "incident response runbook", "priority": 2}
{"topic": "Recommended: Monitoring at Scale", "type": "rss", "url": "https://prometheus.io/blog/feed.xml", "priority": 3}
```

### Cloud & Infrastructure
```jsonl
{"topic": "Recommended: Cloud Architecture Patterns", "type": "rss", "url": "https://aws.amazon.com/blogs/architecture/feed/", "priority": 2}
{"topic": "Recommended: Kubernetes Operators", "type": "github_search", "query": "kubernetes operator pattern", "priority": 4}
```

### AI & Machine Learning
```jsonl
{"topic": "Recommended: RAG Best Practices", "type": "github_search", "query": "retrieval augmented generation", "priority": 5}
{"topic": "Recommended: Vector Databases", "type": "github_search", "query": "vector database embeddings", "priority": 5}
```

### Software Engineering
```jsonl
{"topic": "Recommended: Clean Code Practices", "type": "github_search", "query": "clean code best practices", "priority": 6}
{"topic": "Recommended: Testing Strategies", "type": "github_search", "query": "testing strategy pytest", "priority": 6}
```

---

## Alternative Locations

### Location 2: Offline Fixtures (for testing)
**Path**: `Library/knowledge/feeds/_fixtures/recommended_websites_fixture.jsonl`

**When to use**: When you want offline testing without live API calls

```jsonl
{"topic": "Recommended: DevOps Best Practices", "type": "rss", "url": "https://devops-guide.example.com/feed", "priority": 5}
```

### Location 3: Research Documentation (for long-form guidance)
**Path**: `Library/docs/research/RECOMMENDED_WEBSITES_REGISTRY.md`

**When to use**: When you need detailed context and human-readable explanations

---

## Validation

After adding websites, validate the system:

```bash
# Validate discovery contracts
python3 Library/scripts/validate_discovery_contracts.py

# Validate research guidance protocol
python3 Library/scripts/validate_research_guidance_protocol.py

# Run discovery pipeline test
python3 Library/scripts/test_discovery_engine.py
```

---

## Output Locations

After running discovery, check:

| Location | Content |
|----------|---------|
| `Library/runs/knowledge/feeds/` | Collected items from your websites |
| `Library/knowledge/feeds/` | Live feed collections |
| `Library/knowledge/research/` | Generated research artifacts |
| `Library/runs/runs/<run_id>/` | Execution logs and metrics |

---

## Next Steps

1. **Now** (5 min): Create `recommended_websites.jsonl` with 5-10 entries
2. **Today** (10 min): Run discovery pipeline and verify output
3. **This Week** (15 min): Create documentation in `RECOMMENDED_WEBSITES_REGISTRY.md`
4. **Next Sprint**: Integrate with Merlin research manager

---

## Quick Command Reference

```bash
# Create the file
touch C:\Dev Library\AaroneousAutomationSuite\Library\seeds\recommended_websites.jsonl

# Add entries (replace with your URLs)
echo '{"topic": "Recommended: Example", "type": "rss", "url": "https://example.com/feed", "priority": 5}' >> Library/seeds/recommended_websites.jsonl

# Run discovery
python3 Library/scripts/aas_discovery.py run --profile public --out ./discovery_output

# Check status
python3 Library/scripts/aas_discovery.py queue status --out ./discovery_output

# View collected items
cat Library/runs/knowledge/feeds/rss/*.jsonl | head -20
```

---

For detailed information, see: `RECOMMENDED_WEBSITES_INTEGRATION_MAP.md`

