# Research Note: tpl-omni-A2E9F1
## Objective: Cross-lane dependency graph visualization

### Concept
AAS tasks are split into Lanes A/B/C/D. However, many tasks have cross-lane dependencies (e.g., a Lane B task depends on a Lane A schema). We need a visualization tool to identify these bottlenecks and optimize the scheduling.

### Implementation Ideas
1. **Mermaid.js Integration**: Automatically generate Mermaid diagrams from the `BACKLOG_POOL_V1.json` dependency fields.
2. **Dashboard Graph**: A D3.js or similar visualization on the `scripts/prompting/dashboard.py` (web version).
3. **Critical Path Analysis**: Highlighting the "longest pole" in the roadmap.

### Next Steps
- Implement `scripts/prompting/generate_dependency_graph.py`.
