# Open Questions (Phase 4/5)

This is a living list of open questions for Mesh (Phase 4) and Swarm (Phase 5).

## Mesh (Discovery)

1) Advertisement scope
- Do we advertise at plugin-level, hive-level, or both?
- If both, do we treat hive-level advertisements as aggregates?

2) TTL defaults
- What is the default `ttlSec` for advertisements?
- Do we refresh periodically or only on change?

3) Transport hints
- Do we standardize transport strings (e.g. `event_bus`, `nats`, `outbox`, `plugin_rpc`)?
- Should we include optional endpoint details in advertisements (HTTP/ws/grpc URL)?

4) Contract refs
- For contracts, do we reference `$id` URIs only, or also include filenames?

## Swarm (Membership + Failover)

1) Node identity
- What is the durable `nodeId` source (hostname, configured id, generated id)?
- How do we avoid collisions across machines?

2) Health semantics
- What are the minimum required health signals for membership?
- Do we need per-capability health (e.g. capability degraded even if node ok)?

3) Assignment authority
- Single coordinator (MVP) vs multi-coordinator with eventual consistency?
- Where does the coordinator live (hub, dedicated service, plugin)?

4) Weights and priorities
- Do we use static weights, dynamic weights, or both?
- How do we keep selection deterministic when weights tie?

## Router

1) Version negotiation
- Do we need explicit version range requests (`name@^1`), or keep exact-only?

2) Fanout definition
- Which operations are allowed to fanout (best-effort only)?
- How do we prevent duplicates if fanout is used?
