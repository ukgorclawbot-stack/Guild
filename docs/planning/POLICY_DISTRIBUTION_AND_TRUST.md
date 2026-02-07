# Policy Distribution and Trust Model (Draft)

This doc defines how policy/config messages can be distributed across the comm
network and how receivers decide what to trust.

It applies to:
- memory policies (ingestion/replication/consolidation)
- resource routing policy
- embedding config

## Core rules

1) Local config is authoritative by default
- Bus-published policies are ignored unless explicitly enabled.

2) Policies are scoped
- Policies should include `policyId` and intended scope (implicit or explicit).
- Prefer per-hive policies first; avoid global policies by default.

3) Policies are auditable
- Every applied policy change must be logged as a decision.

4) Safety boundaries are absolute
- No policy can override: "no secrets", schema validation, boundary firewall.

## Distribution modes

### Mode A: Local-only (default)

- Load policy from a local file.
- Operators change policy via repo/config management.

Pros:
- deterministic
- easiest to audit

### Mode B: Bus-distributed (opt-in)

- A policy payload is published as a control-plane event.
- Receivers apply it only if:
  - distribution is enabled
  - sender is allowed
  - policy signature/trust checks pass (if implemented)

Pros:
- faster response

Cons:
- higher risk if sender trust is weak

## Sender allowlisting (planning)

Receivers should allowlist by:
- `source.instanceId`
- `source.component`
- (optional) `source.hiveId` if included in payload

## Precedence

Recommended precedence order:
1) hardcoded safe defaults
2) local file policy
3) environment overrides
4) bus-published policy (only if enabled)

## Acceptance (Planning)

- A node never changes behavior due to bus policies unless explicitly enabled.
- Applied bus policy changes are logged with trace/correlation ids.
