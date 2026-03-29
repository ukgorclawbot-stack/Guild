# Control Plane Data Plane DB Ownership AAS Consumer Contract

AAS operates as a READ-ONLY consumer of the `Library/` catalog.

1. **AAS MAY read** files in `Library/catalog/` and `Library/docs/source-of-truth/` during its lifecycle checks and operations.
2. **AAS MUST NOT write** directly to the JSON payloads in `Library/catalog/`.
3. **AAS MUST execute writes via canonical Merlin interfaces** (or `agent-smith` where permitted) to modify those files.

AAS will read these specific canonical tables:
- `component_versions.json`
- `component_lifecycle_index.json`
- `resource_catalog.json`
- `blueprint_archive_index.json`
- `dependency_graph.json`
- `dependency_usage_index.json`
- `DEPENDENCY_TRACKING_CONTRACT.md`
- `CONTROL_PLANE_DB_EXPORT_MANIFEST.json`

Library owns control-plane canonical artifacts.
AAS Hub owns runtime data-plane databases.
AAS may build derived read models/mirrors from Library canonical artifacts.
AAS must not directly mutate Library canonical artifact files.
proposal/evidence handoff

## Pointer Contract
Upstream source of truth: `Library/docs/source-of-truth/DEPENDENCY_TRACKING_CONTRACT.md`
