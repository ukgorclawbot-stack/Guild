# Cross-Repo Change Checklist

Date: YYYY-MM-DD
Task ID: AAS-XXXX
Owner: <agent/person>

## 1) Scope Declaration
- Target repo:
- Allowed roots (explicit):
- Out-of-scope roots:
- Why this must cross repos:

## 2) Compatibility Contract
- Contract IDs touched:
- Contract versions:
- Change type:
  - [ ] Additive
  - [ ] Behavior-preserving internal refactor
  - [ ] Breaking (requires new version)
- Backward compatibility plan:

## 3) Implementation Split
- Sub-repo changes first:
- AAS control-plane/orchestration changes second:
- Submodule pointer update needed:
  - [ ] Yes
  - [ ] No

## 4) Validation Commands
### Sub-repo validation
```bash
# Add exact commands used
```

### AAS validation
```bash
# Add exact commands used
```

### Runtime verification
```bash
# Add health/system checks used
```

## 5) Search/Index Safety
- [ ] Used scoped roots only
- [ ] Avoided broad parent scans (`/mnt/c`, `C:\`)
- [ ] Used existing `.ignore` / `.rgignore` constraints
- [ ] Kept concurrency minimal

## 6) Handoff Artifacts
- Runbook reference:
- Handoff doc path:
- Log paths:
- Commit SHAs (sub-repo then AAS):

## 7) Release Decision
- [ ] Ready to merge
- [ ] Blocked (list blockers)
- [ ] Requires follow-up migration window

## Notes
- Keep this file copied per task under `.aas/alignment/` when the change spans more than one repo.
