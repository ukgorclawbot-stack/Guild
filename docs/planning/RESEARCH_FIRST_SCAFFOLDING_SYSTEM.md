# Research-First Self-Scaffolding System (Draft)

This doc plans a research-first pipeline that can discover, evaluate, and
compose external components into an AAS-compatible scaffold.

This is NOT "copy random repos into prod".
It is:
- contract-driven discovery
- explicit evaluation gates
- auditable integration plans
- scaffolding as generated code + tests + configs

## Core architecture (planned)

### 1) Intelligent dependency resolver

Inputs:
- natural language requirements
- constraints (language/runtime, license, security posture)

Outputs:
- ranked candidate components
- a dependency graph with version choices

Implementation posture:
- start deterministic and conservative
- expand ecosystems one by one

### 2) Component knowledge graph

We maintain a graph of:
- components (repos/packages/modules)
- capabilities (what they provide)
- edges (depends-on, integrates-with)
- integration patterns (adapters/middlewares)

Storage options:
- Phase 1: memory-backed index (Tier 1) + semantic search (optional)
- Phase 2: graph store (optional) for multi-hop queries

### 3) Research agents (roles)

Discovery agent:
- finds candidate repos/packages for a requirement

Analysis agent:
- evaluates quality/security/license/compatibility

Integration agent:
- produces an explicit integration plan

Scaffolding agent:
- generates project structure, configuration, tests

## Guardrails

- License must be tracked and enforceable.
- Security scanning is mandatory before adopting external code.
- No direct vendoring without an explicit integration plan.
- Keep artifacts micro-batched and reviewable.

## Contracts (MVP draft)

Discovery:
- `ResearchDiscoveryRequest`
- `ResearchDiscoveryResult`

Follow-ons (now drafted):
- `ResearchAnalysisResult`
- `IntegrationPlan`
- `ScaffoldRequest` / `ScaffoldResult`

## Where this fits in AAS

- Implement as a capability provider (core or plugin):
  - `research.discovery@1.0.0`
  - `research.analyze@1.0.0`
  - `research.integrate@1.0.0`
  - `research.scaffold@1.0.0`

- Use universal envelopes for cross-process/cross-node orchestration.
- Persist results and decisions in Tier 1 memory under `scope=task:*`.
