# AaroneousAutomationSuite - Recommended Websites Integration Map

**Date**: March 26, 2026  
**Directory**: C:\Dev Library\AaroneousAutomationSuite

## Executive Summary

This document maps the directory structure, ingestion points, and configuration areas in AaroneousAutomationSuite for adding recommended websites and research materials. The system uses a **policy-gated, offline-first discovery pipeline** with seed-based ingestion that feeds into a unified research knowledge management system.

---

## 1. Directory Structure Overview

### Primary Modules

```
AaroneousAutomationSuite/
├── Library/                           # Shared operational layer (recommended focus)
│   ├── seeds/                         # SEED INGESTION POINT (Primary)
│   ├── knowledge/                     # Research artifacts & knowledge base
│   ├── discovery_engine/              # Discovery pipeline configuration
│   ├── docs/research/                 # Research guidance & templates
│   ├── contracts/                     # Discovery contracts & schemas
│   └── scripts/                       # Discovery & validation scripts
│
├── Merlin/                            # Research manager & autonomous agent
│   ├── artifacts/research_manager/    # Research sessions & history
│   ├── docs/research/                 # Merlin research documentation
│   └── knowledge/                     # Merlin research artifacts
│
├── docs/research/                     # Root-level research documentation
└── runs/                              # Pipeline execution artifacts
```

---

## 2. Ingestion Points (Input Directories)

### 2.1 PRIMARY: Library Seeds Directory
**Path**: `C:\Dev Library\AaroneousAutomationSuite\Library\seeds\`

**Purpose**: Serves as the primary data ingestion point for research topics and resource URLs

**Current Files**:
- `continuous_research_seeds.jsonl` - Main seed file with 62 research topics
- `seeds.local.jsonl` - Local-only seeds (guild patterns, policy architecture)

**Format**: JSONL (newline-delimited JSON)

**Seed Structure**:
```json
{
  "topic": "string",                    # Research topic/title
  "type": "github_search|rss|...",     # Collector type
  "query": "string",                    # Search query or topic description
  "url": "https://...",                 # (for RSS feeds)
  "priority": 1-10                      # Priority level (1=highest)
}
```

**How to Add Recommended Websites**:
```json
{"topic": "Recommended: Best Practices for DevOps", "type": "rss", "url": "https://example.com/feed", "priority": 5}
{"topic": "Recommended: Vector Database Optimization", "type": "github_search", "query": "vector database optimization best practices", "priority": 6}
```

---

### 2.2 SECONDARY: Knowledge Feeds Directory
**Path**: `C:\Dev Library\AaroneousAutomationSuite\Library\knowledge\feeds\`

**Purpose**: Collected items from various sources (GitHub, RSS, local fixtures)

**Current Structure**:
```
feeds/
├── _fixtures/
│   └── discovery_fixture_feed.jsonl    # Offline test fixtures
└── (runtime-generated sources)
    ├── github_search/
    ├── github_trending/
    ├── rss/
    └── local_cache/
```

**Note**: This directory is populated by the discovery engine at runtime. Source data should be added to seeds, not directly here.

---

### 2.3 TERTIARY: Queue Configuration
**Path**: `C:\Dev Library\AaroneousAutomationSuite\Library\queue\`

**Files**:
- `seeds.local.jsonl` - Local seeds (guild-specific)
- `README.md` - Queue documentation

**Purpose**: Manages work item queue for discovery pipeline

---

## 3. Configuration Files & References

### 3.1 Discovery Engine Configuration
**Path**: `C:\Dev Library\AaroneousAutomationSuite\Library\discovery_engine\`

**Files**:
- `README.md` - Discovery pipeline documentation
- `role_routing.json` - Role-based routing configuration

**Key Configuration**:
- Profile: `public` (offline-first), `experimental` (live with auth)
- Collectors: github_search, github_trending, rss, local_fixture
- Publishers: git (local commit), pr (GitHub PR), stage (staging area)

**CLI Entry**:
```bash
python3 scripts/aas_discovery.py run --profile public --out ./_out/discovery
python3 scripts/aas_discovery.py run --profile experimental --allow-live-automation
```

---

### 3.2 Research Guidance & Contracts
**Path**: `C:\Dev Library\AaroneousAutomationSuite\Library\contracts\`

**Key Files**:
- `contracts/discovery/` - Discovery contract schemas
- `contracts/governance/research_method_*.schema.json` - Research method contracts
- `contracts/examples/governance/research_method_*.example.json` - Example payloads

**Research Schema**: Located in `Library/docs/source-of-truth/schemas/`
- `research_context_packet.schema.json`
- `research_observation.schema.json`
- `research_diagnosis.schema.json`
- `research_decision.schema.json`
- `research_event_envelope.schema.json`

---

## 4. Documentation Files Explaining Workflows

### 4.1 Key Documentation Files

| File | Path | Purpose |
|------|------|---------|
| **README.md** | `Library/` | Entry point; lists all canonical docs |
| **ONBOARDING.md** | `Library/` | Onboarding guide (validation, setup) |
| **ARCHITECTURE.md** | `Library/` | System architecture overview |
| **INDEX.md** | `Library/` | Canonical documentation index |
| **knowledge/README.md** | `Library/` | Knowledge layout & artifact contract |
| **RESEARCH_GUIDANCE_PROTOCOL.md** | `Library/docs/research/` | Research methodology & observation contracts |
| **discovery_engine/README.md** | `Library/` | Discovery pipeline CLI & behavior |

### 4.2 Research Documentation Path
**Path**: `C:\Dev Library\AaroneousAutomationSuite\Library\docs\research\`

**Key Files**:
- `RESEARCH_GUIDANCE_PROTOCOL.md` - Core research protocol (observation, diagnosis, decision)
- `SUGGESTIONS_BIN.md` - Collection of research ideas & recommendations
- `templates/RESEARCH_PROJECT_TEMPLATE.md` - Project template
- `templates/RESEARCH_RUN_CHECKLIST.md` - Run checklist
- `examples/` - Real example payloads for all research types

---

## 5. Knowledge Management System

### 5.1 Knowledge Artifact Structure
**Path**: `C:\Dev Library\AaroneousAutomationSuite\Library\knowledge\research\`

**Structure**: `<YYYY>/<MM>/<DD>/<slug>.md`

**Artifact Template Contract** (required):
```markdown
---
title: "Research Title"
date: "YYYY-MM-DD"
source: ["url1", "url2"]
canonical_url: "https://primary-source.com"
tags: ["tag1", "tag2"]
confidence: 0.85
run_id: "run-xxx"
---

# Summary
...

# Why This Matters To AAS
...

# Technical Notes
...

# Integration Ideas (AAS)
...

# Risks / Policy Notes
...

# Action Items
- [ ] Item 1
```

---

## 6. Research Manager (Merlin Integration)

### 6.1 Merlin Research Manager
**Path**: `C:\Dev Library\AaroneousAutomationSuite\Merlin\`

**Key Components**:
- `merlin_research_manager.py` - Core research manager implementation
- `plugins/research_manager.py` - Plugin interface
- `artifacts/research_manager/` - Research sessions (read-only data store)
- `docs/research/` - Research documentation

**Research Manager Features**:
- Session-based research organization
- Method/recommendation contracts
- Error payload tracking
- Capabilities introspection

---

## 7. Scripts & Automation

### 7.1 Discovery Script
**Path**: `C:\Dev Library\AaroneousAutomationSuite\Library\scripts\aas_discovery.py`

**Key Commands**:
```bash
# Run discovery (offline, public profile)
python3 scripts/aas_discovery.py run --profile public --out ./_out/discovery

# Run with custom role routing
python3 scripts/aas_discovery.py run --profile public --out ./_out/discovery \
  --role-routing-file discovery_engine/role_routing.json

# Run experimental with live collectors
python3 scripts/aas_discovery.py run --profile experimental --allow-live-automation

# Queue management
python3 scripts/aas_discovery.py queue status --out ./_out/discovery
```

### 7.2 Research Validation Scripts
- `validate_research_guidance_protocol.py` - Validates research artifact compliance
- `probe_merlin_research_manager_capabilities.py` - Tests research manager capabilities
- `run_idp_ingestion_
