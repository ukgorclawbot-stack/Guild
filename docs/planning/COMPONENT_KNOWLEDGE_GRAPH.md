# Component Knowledge Graph (Draft)

This doc defines the component graph model used by the research-first
scaffolding system.

MVP uses a simple index. The "graph" is conceptual until a graph store is
introduced.

## Nodes

Component node fields (minimum):
- `id` (stable)
- `type`: `repo` | `package` | `module`
- `name`
- `ecosystem`: `github` | `pypi` | `npm` | `cargo`
- `version` (optional)
- `license` (optional)
- `urls`: repo/docs/homepage
- `signals`: stars, forks, lastUpdatedUtc, release cadence

## Edges

Edge types:
- `depends_on`
- `integrates_with`
- `replaces`

Edge fields (minimum):
- `fromId`, `toId`, `type`
- `notes`

## Queries we care about

- "Find components that satisfy requirement X"
- "Given component A, what does it depend on?"
- "Given a set of constraints, produce a minimal dependency set"

## Storage strategy

Phase 1:
- store nodes/edges as memory items
- optional semantic search over node descriptions

Phase 2:
- external graph store (optional)
