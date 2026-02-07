# Research Governance: Security and License (Draft)

This doc defines governance rules for adopting external components.

Goal:
- enable research-driven scaffolding without importing unsafe or incompatible
  code.

## License compliance

Rules:
- Every candidate must have a detectable license.
- Use an allowlist for licenses.
- Track licenses across dependency trees.

Artifacts:
- store license info in the component graph
- record an explicit adoption decision in `decisions/*`

## Security scanning

Minimum scans before adoption:
- dependency audit
- static analysis (Semgrep where applicable)

Optional deep scans:
- CodeQL

Rules:
- do not auto-import code that fails scans
- treat scan warnings as first-class review items

## Provenance

Track:
- source URL
- version/tag/commit
- retrieval timestamp

## Acceptance (Planning)

- A component cannot be adopted without license + scan results.
- Adoption creates an auditable record.
