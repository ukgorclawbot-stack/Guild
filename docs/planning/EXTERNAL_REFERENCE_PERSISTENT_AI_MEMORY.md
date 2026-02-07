# External Reference: savantskie/persistent-ai-memory

Repo:
- https://github.com/savantskie/persistent-ai-memory

This note captures what looks useful and what does not map cleanly to AAS.

## Potentially useful ideas

- Embedding provider primary/fallback pattern with a JSON config file.
- MCP server as a tool interface layer (clear separation of "tools" and "core").
- SQLite-backed storage with explicit maintenance tasks:
  - vacuum/reindex/analyze
  - retention policies
  - dedupe routines

## Mismatches with AAS goals

- Architecture is monolithic (single large module) vs AAS kernel/plugin boundaries.
- Focus is conversation and semantic memory, not a scoped shared blackboard.
- Uses local timezone timestamps in places; AAS prefers UTC for distributed consistency.
- Not contract-first in the AAS sense (versioned payload schemas + universal envelope).

## Best use for AAS

- Use as reference/inspiration for Phase 3.6 semantic memory:
  - provider config conventions
  - operational maintenance patterns

Avoid direct vendoring:
- Prefer implementing semantic memory as an AAS capability/provider (core or plugin)
  using AAS contracts.
