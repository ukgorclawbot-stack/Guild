# Memory Security and Governance (Draft)

This doc defines safety rules and governance knobs for the memory layer.

## Hard rules

- No secrets in memory.
- Shared memory must be treated as potentially accessible to multiple components.

## Controls (planned)

Namespace policy:
- allowlist/denylist namespaces (per scope)

Key policy:
- denylist key prefixes (e.g. `secrets/`)

Size limits:
- max value size per item
- max items per scope/namespace

## Audit

Recommendations:
- emit EventEnvelope for writes (upsert/delete)
- keep an append-only log for debugging (outbox can serve this role)

## Redaction

If storing a reference to sensitive data:
- store only a pointer (artifact path, url, hash)
- never store the raw secret
