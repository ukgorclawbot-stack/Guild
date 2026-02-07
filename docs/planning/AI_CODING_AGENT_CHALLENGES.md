# AI Coding Agent Challenges (Draft)

This doc captures common failure modes when using AI coding agents and the
scaffold strategies to mitigate them.

The goal is consistent, reviewable output without over-engineering.

## 1) Silent failures and degraded code quality

Mitigations:
- require tests for each micro-batch
- require explicit success criteria
- add contract validation gates

## 2) Developer skill atrophy (over-reliance)

Mitigations:
- keep human review of key invariants
- require short design notes for major decisions

## 3) Context window limitations

Mitigations:
- use context files (`.codex-rules.md`, `GEMINI.md`)
- micro-batch work; avoid mega-prompts
- checkpoint messages for long sessions

## 4) Security vulnerabilities in generated code

Mitigations:
- dependency audit before release
- structured security review for IO/network changes
- never store secrets in memory

## 5) Inconsistent quality across models

Mitigations:
- pin models per workflow
- golden prompt/test suite
- record model id in telemetry

## 6) Hallucinated dependencies and APIs

Mitigations:
- require verification of imports and versions
- prefer existing repo patterns
- fail fast if dependency is missing

## 7) Debugging challenges

Mitigations:
- always paste full error traces with file:line
- keep repro steps minimal and explicit

## 8) Code clutter and over-engineering

Mitigations:
- enforce "smallest viable" implementation
- avoid adding abstractions without a concrete second use

## 9) Outdated solutions

Mitigations:
- prefer repo-local patterns and constraints
- record assumptions in planning docs

## 10) Integration issues with existing systems

Mitigations:
- map dependencies before changes
- keep interfaces contract-first
- add compatibility tests for routers/envelopes

## Acceptance (Planning)

- Each micro-batch has:
  - a plan
  - contract/test gate
  - a clear success condition
