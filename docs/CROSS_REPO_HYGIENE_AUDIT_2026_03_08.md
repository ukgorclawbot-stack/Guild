# Cross-Repo Release Hygiene & Drift Audit

**Date**: 2026-03-08  
**Scope**: `Guild`, `Workbench`, `Library`, `Maelstrom`, `MyFortress`, `Merlin`, `AndroidApp`, `opencode`  
**Goal**: Identify high-leverage non-Phase work to improve release velocity and reduce risk.

---

## Executive Summary

The best immediate non-Phase assignment is a **cross-repo release hygiene pass**.

### Why this is highest leverage
- It reduces merge friction across multiple active repos.
- It catches drift and consistency issues before they become blockers.
- It gives a shared baseline for CI, docs, env onboarding, and test reliability.

---

## Current Status Snapshot

### Branch / cleanliness / drift

| Repo | Current Branch | Dirty Files | Default Branch (detected/known) | Drift vs Default |
|---|---|---:|---|---|
| Guild | not-a-git-repo (local folder) | n/a | main (known) | n/a |
| Workbench | `main` | 0 | unknown locally (known: main) | n/a |
| Library | `feat/omnidirectional-discovery-v0.12.0` | 0 | unknown locally (known: main) | feature branch active |
| Maelstrom | `main` | 0 | unknown locally (known: main) | n/a |
| MyFortress | `main` | 0 | unknown locally (known: main) | n/a |
| Merlin | `main` | 0 | unknown locally (known: main) | n/a |
| AndroidApp | `main` | 0 | unknown locally (known: main) | n/a |
| opencode | `aas/autopilot` | 0 | `dev` (known) | `origin/dev...HEAD = 0 behind / 4 ahead` |

### Quick hygiene indicators

| Repo | README | Env Template | CI Workflows | Python marker | Node marker | .NET marker | Tests dir |
|---|---:|---:|---:|---:|---:|---:|---:|
| Workbench | ✅ | ❌ | 12 | ❌ | ❌ | ✅ | ✅ |
| Library | ✅ | ❌ | 5 | ✅ | ❌ | ❌ | ❌ |
| Maelstrom | ✅ | ❌ | 3 | ❌ | ❌ | ✅ | ✅ |
| MyFortress | ✅ | ✅ | 2 | ✅ | ❌ | ❌ | ✅ |
| Merlin | ✅ | ✅ | 2 | ✅ | ❌ | ❌ | ✅ |
| AndroidApp | ✅ | ✅ | 2 | ❌ | ❌ | ❌ | ❌ |
| opencode | ✅ | ❌ | 26 | ❌ | ✅ | ❌ | ❌ |

---

## Prioritized Work Queue (non-Phase)

## P0 (Do first)
1. **Standardize env templates**
   - Add `.env.example` in repos missing one: `Workbench`, `Library`, `Maelstrom`, `opencode`.
   - Ensure each includes minimal required variables and comments.

2. **Library test baseline**
   - `Library` has Python markers but no `tests/` directory detected.
   - Add a smoke test suite and CI gate to prevent regressions.

3. **Guild repo normalization**
   - Local `Guild` folder appears non-git in this workspace path.
   - Verify canonical repo location and ensure it is tracked (or sync subtree/submodule strategy).

## P1 (High value)
4. **Cross-repo runbook consistency**
   - Normalize README sections: `Setup`, `Run`, `Test`, `Troubleshoot`.
   - Add one-liner verification command per repo.

5. **CI policy alignment**
   - Ensure every repo has at least: lint + unit test + basic build check.
   - Keep matrix minimal and fast to avoid pipeline fatigue.

6. **opencode autopilot readiness pass**
   - Branch `aas/autopilot` is clean and ahead by 4 commits over `dev`.
   - Run final smoke checks and prepare merge PR summary/changelog.

## P2 (Nice-to-have)
7. **Dependency drift report**
   - Emit dependency inventory by ecosystem and flag outdated critical packages.

8. **Repo metadata harmonization**
   - Add CODEOWNERS, issue templates, and consistent PR templates where missing.

---

## Best Assignment to Give Next (recommended)

**Assignment**: “Run a cross-repo release hygiene remediation pass and open PR-ready patches.”

### Deliverables
- A patch set for env templates, test bootstrap, and README command normalization.
- A CI alignment checklist with pass/fail status per repo.
- A merge-readiness note for `opencode` (`aas/autopilot` → `dev`).

### Estimated effort
- Initial remediation pass: **2–4 hours**
- Validation and polish: **1–2 hours**

---

## Suggested Acceptance Criteria

- [ ] `.env.example` exists in every target repo.
- [ ] Every repo has a documented run/test command in README.
- [ ] Every repo has at least one automated validation workflow.
- [ ] `Library` has executable smoke tests in CI.
- [ ] `opencode` autopilot merge note is complete and actionable.

---

## Notes

- All checked repos are currently clean (`DirtyFiles = 0`) where git metadata is present.
- `Guild` requires repo-location clarification in this workspace before automated git drift checks can be completed.
