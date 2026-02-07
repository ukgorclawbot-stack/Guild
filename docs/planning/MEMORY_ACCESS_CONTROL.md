# Memory Access Control (Draft)

This doc defines an access control model for memory.

MVP can be permissive, but the model should exist so we can harden later.

## Dimensions

Access can be gated by:
- scope (session/task/hive/global)
- namespace
- operation (upsert/query/search/delete)
- caller identity (componentId)

## Default posture

- allow local hive components to access `hive:*` scopes
- deny replication of `session:*` by default
- deny write to `global` by default (derived only)

## Acceptance (Planning)

- Policies can deny writes to restricted namespaces.
- Policies can restrict global reads.
